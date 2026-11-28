import asyncio, json, shutil, subprocess
from dataclasses import dataclass


@dataclass
class Match:
    title: str
    artist: str
    album: str = ""
    cover: str = ""
    year: str = ""
    confidence: float = 0.0
    source: str = ""

    @property
    def key(self):
        return f"{self.artist.lower().strip()}|{self.title.lower().strip()}"


async def _shazamio(wav: str) -> Match | None:
    from shazamio import Shazam
    shazam = Shazam()
    recognize = getattr(shazam, "recognize", None) or getattr(shazam, "recognize_song")
    out = await recognize(wav)
    track = out.get("track") or {}
    if not track.get("title"):
        return None
    score = 0.0
    if out.get("matches"):
        score = float(out["matches"][0].get("score", 0.72))
    meta = {}
    for sec in track.get("sections", []):
        for item in sec.get("metadata", []):
            meta.setdefault(item.get("title", "").lower(), item.get("text", ""))
    return Match(
        title=track["title"],
        artist=track.get("subtitle", ""),
        album=meta.get("album", ""),
        cover=track.get("images", {}).get("coverart", ""),
        year=meta.get("released", ""),
        confidence=score,
        source="shazam",
    )


def _songrec(wav: str) -> Match | None:
    if not shutil.which("songrec"):
        return None
    p = subprocess.run(["songrec", "recognize", "-c", "--json", wav],
                       capture_output=True, text=True, timeout=45)
    if p.returncode != 0 or not p.stdout.strip():
        return None
    data = json.loads(p.stdout)
    track = data.get("track") or {}
    if not track.get("title"):
        return None
    return Match(title=track["title"], artist=track.get("subtitle", ""),
                 cover=track.get("images", {}).get("coverart", ""),
                 confidence=0.75, source="songrec")


async def identify(wav: str) -> Match | None:
    try:
        m = await _shazamio(wav)
        if m:
            return m
    except Exception:
        pass
    return await asyncio.to_thread(_songrec, wav)
