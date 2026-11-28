import asyncio, csv, io, json, tempfile, subprocess
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import config, library, youtube
from .capture import Capture
from .recognize import identify
from .enrich import musicbrainz
from .downloader import download

settings = config.Settings.load()
capture = Capture(settings)
clients: set[WebSocket] = set()
loop_ref = None


@asynccontextmanager
async def lifespan(app):
    global loop_ref
    library.init()
    loop_ref = asyncio.get_running_loop()
    task = asyncio.create_task(scanner())
    yield
    task.cancel()
    capture.stop()


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")


async def emit(event, **payload):
    msg = json.dumps({"event": event, **payload}, ensure_ascii=False)
    for ws in list(clients):
        try:
            await ws.send_text(msg)
        except Exception:
            clients.discard(ws)


def passes(m) -> bool:
    if not m.artist or m.confidence < settings.confidence_min:
        return False
    return not library.recent_duplicate(m.key, settings.cooldown_minutes)


async def handle_match(m, trigger):
    if not passes(m):
        return None
    extra = await musicbrainz(m.title, m.artist)
    m.year = m.year or extra.get("year", "")
    cid = library.add(m, trigger)
    payload = library.as_dict(library.get(cid))
    payload.update({"format": settings.format, "quality": settings.quality,
                    "trigger": trigger})
    await emit("candidate", **payload)

    if trigger == "manual" or settings.auto_save:
        await queue_download(cid)
    if settings.auto_youtube and settings.auto_playlist:
        await asyncio.to_thread(safe_playlist, m.title, m.artist)
    return cid


def safe_playlist(title, artist):
    try:
        youtube.add_to_playlist(title, artist, settings.playlist_name)
    except Exception as e:
        print("playlist:", e)


async def identify_wav(wav, trigger):
    m = await identify(wav)
    if not m:
        return None
    return await handle_match(m, trigger)


async def scanner():
    while True:
        try:
            if settings.mode == "continuous":
                capture.start()
                if capture.loudness() > capture.gate:
                    wav = capture.grab_wav()
                    if wav:
                        await identify_wav(wav, "continuous")
            else:
                capture.stop()
        except Exception as e:
            await emit("error", message=str(e))
        await asyncio.sleep(settings.scan_interval)


async def queue_download(cid: int):
    row = library.get(cid)
    if not row:
        return
    match = dict(row)

    def hook(d):
        if d.get("status") == "downloading" and loop_ref:
            pct = d.get("_percent_str", "").strip()
            asyncio.run_coroutine_threadsafe(emit("progress", id=cid, pct=pct), loop_ref)

    try:
        folder = await download(match, settings, hook)
        library.mark_folder(cid, str(folder))
        await emit("downloaded", id=cid, folder=str(folder))
    except Exception as e:
        library.mark_failed(cid)
        await emit("error", message=f"Download falhou: {e}")


@app.get("/")
def index():
    return FileResponse("static/index.html")


@app.get("/manifest.webmanifest", include_in_schema=False)
def pwa_manifest():
    return FileResponse("static/manifest.webmanifest", media_type="application/manifest+json")


@app.get("/sw.js", include_in_schema=False)
def service_worker():
    return FileResponse(
        "static/sw.js", media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"})


@app.get("/api/settings")
def get_settings():
    return settings.__dict__


@app.post("/api/settings")
async def set_settings(payload: dict):
    for k, v in payload.items():
        if k in config.Settings.__annotations__:
            setattr(settings, k, v)
    settings.save()
    return {"ok": True}


@app.post("/api/pick-folder")
async def pick_folder():
    def pick():
        import tkinter as tk
        from tkinter import filedialog
        r = tk.Tk()
        r.withdraw()
        r.attributes("-topmost", True)
        p = filedialog.askdirectory()
        r.destroy()
        return p

    path = await asyncio.to_thread(pick)
    if path:
        settings.base_dir = path
        settings.save()
    return {"path": path}


@app.post("/api/mode/{mode}")
async def set_mode(mode: str):
    if mode not in ("ondemand", "continuous"):
        raise HTTPException(400)
    settings.mode = mode
    settings.save()
    capture.start() if mode == "continuous" else capture.stop()
    return {"mode": mode}


@app.post("/api/listen")
async def listen():
    capture.start()
    await asyncio.sleep(settings.segment_seconds)
    wav = capture.grab_wav()
    if not wav:
        return {"id": None}
    cid = await identify_wav(wav, "manual")
    if not cid:
        return {"id": None}
    payload = library.as_dict(library.get(cid))
    payload.update({"format": settings.format, "quality": settings.quality,
                    "auto": settings.auto_save})
    return payload


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    suffix = Path(file.filename or "audio").suffix or ".bin"
    raw = Path(tempfile.mkstemp(suffix=suffix)[1])
    raw.write_bytes(await file.read())
    wav = raw.with_suffix(".16k.wav")
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw),
                        "-t", "20", "-ac", "1", "-ar", "16000", str(wav)], check=True)
    except subprocess.CalledProcessError:
        raise HTTPException(400, "Formato de áudio não suportado")
    cid = await identify_wav(str(wav), "upload")
    if not cid:
        return {"id": None}
    payload = library.as_dict(library.get(cid))
    payload.update({"format": settings.format, "quality": settings.quality,
                    "auto": settings.auto_save})
    return payload


@app.get("/api/history")
def history():
    return [library.as_dict(r) for r in library.all_rows()]


@app.delete("/api/history")
def clear_history():
    library.clear()
    return {"ok": True}


@app.post("/api/history/{cid}/download")
async def download_one(cid: int):
    if not library.get(cid):
        raise HTTPException(404)
    asyncio.create_task(queue_download(cid))
    return {"queued": True}


@app.post("/api/history/{cid}/youtube")
async def youtube_one(cid: int):
    row = library.get(cid)
    if not row:
        raise HTTPException(404)
    url = youtube.search_url(row["title"], row["artist"])
    library.set_yt(cid, url)
    ok = False
    if settings.auto_playlist and youtube.configured():
        ok = await asyncio.to_thread(safe_playlist, row["title"], row["artist"])
    return {"url": url, "message": "Adicionado à playlist" if ok else "Busca aberta"}


@app.post("/api/youtube/connect")
def yt_connect():
    url = youtube.auth_url()
    if not url:
        return {"url": None, "message": "Defina GOOGLE_CLIENT_ID e GOOGLE_CLIENT_SECRET"}
    return {"url": url, "message": "Autorize no navegador"}


@app.get("/api/youtube/callback")
def yt_callback(code: str):
    youtube.exchange(code)
    return FileResponse("static/index.html")


@app.get("/api/export")
def export():
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["titulo", "artista", "album", "ano", "confianca", "fonte", "pasta", "youtube"])
    for r in library.all_rows(500):
        w.writerow([r["title"], r["artist"], r["album"], r["year"],
                    r["confidence"], r["source"], r["folder"], r["yt_url"]])
    return StreamingResponse(
        iter([out.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=ouvetag.csv"})


@app.websocket("/ws")
async def ws(sock: WebSocket):
    await sock.accept()
    clients.add(sock)
    try:
        while True:
            await sock.receive_text()
    finally:
        clients.discard(sock)
