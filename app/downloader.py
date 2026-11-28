import asyncio
from pathlib import Path

import yt_dlp
from slugify import slugify

FORMATS = {
    720:  "bv*[height<=720]+ba/b[height<=720]/b",
    1080: "bv*[height<=1080]+ba/b[height<=1080]/b",
    1440: "bv*[height<=1440]+ba/b[height<=1440]/b",
    2160: "bv*[height<=2160]+ba/b[height<=2160]/b",
}


def target_dir(match, s) -> Path:
    base = Path(s.base_dir).expanduser() / s.folder_name
    if s.organization == "artist":
        return base / slugify(match["artist"], max_length=80)
    if s.organization == "song":
        return base / slugify(f"{match['artist']} - {match['title']}", max_length=110)
    return base


def run(match, s, progress=None) -> Path:
    folder = target_dir(match, s)
    folder.mkdir(parents=True, exist_ok=True)

    opts = {
        "outtmpl": str(folder / "%(title)s.%(ext)s"),
        "quiet": True, "noprogress": True, "noplaylist": True,
        "default_search": "ytsearch1",
        "writethumbnail": True, "embedthumbnail": True,
        "windowsfilenames": True,
        "progress_hooks": [progress] if progress else [],
    }
    if s.format == "video":
        opts["format"] = FORMATS.get(s.quality, FORMATS[1080])
        opts["merge_output_format"] = "mp4"
        opts["format_sort"] = ["res", "ext:mp4:m4a"]
    else:
        opts["format"] = "ba/b"
        opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": s.audio_format,
            "preferredquality": s.audio_bitrate,
        }]

    query = f"ytsearch1:{match['artist']} {match['title']} audio"
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(query, download=True)
        if info and "entries" in info:
            entries = info.get("entries") or []
            info = entries[0] if entries else None
        if not info:
            raise RuntimeError("Nenhum resultado de download foi encontrado no YouTube.")

    (folder / "info.txt").write_text(
        f"{match['title']}\n{match['artist']}\n{match['album']}\n"
        f"{match.get('year', '')}\nfonte: {match['source']}\n", encoding="utf-8")
    return folder


async def download(match, s, progress=None):
    return await asyncio.to_thread(run, match, s, progress)
