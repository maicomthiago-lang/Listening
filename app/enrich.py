import httpx

UA = {"User-Agent": "OuveTag/1.0 (local)"}


async def musicbrainz(title: str, artist: str) -> dict:
    """Completa ano e ISRC quando o fingerprint não trouxe."""
    try:
        async with httpx.AsyncClient(timeout=8, headers=UA) as c:
            r = await c.get("https://musicbrainz.org/ws/2/recording",
                            params={"query": f'recording:"{title}" AND artist:"{artist}"',
                                    "fmt": "json", "limit": 1})
            rec = (r.json().get("recordings") or [{}])[0]
            return {
                "year": (rec.get("first-release-date") or "")[:4],
                "isrc": (rec.get("isrcs") or [""])[0],
            }
    except Exception:
        return {}
