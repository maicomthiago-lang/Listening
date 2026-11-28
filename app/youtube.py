import os, urllib.parse
from pathlib import Path

SCOPES = ["https://www.googleapis.com/auth/youtube"]
TOKEN = Path(__file__).parent.parent / "yt_token.json"


def search_url(title: str, artist: str) -> str:
    q = urllib.parse.quote_plus(f"{artist} {title} audio")
    return f"https://www.youtube.com/results?search_query={q}"


def configured() -> bool:
    return bool(os.getenv("GOOGLE_CLIENT_ID") and os.getenv("GOOGLE_CLIENT_SECRET"))


def _client_config():
    return {"web": {
        "client_id": os.getenv("GOOGLE_CLIENT_ID"),
        "client_secret": os.getenv("GOOGLE_CLIENT_SECRET"),
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
    }}


def auth_url() -> str | None:
    if not configured():
        return None
    from google_auth_oauthlib.flow import Flow
    flow = Flow.from_client_config(
        _client_config(), SCOPES,
        redirect_uri="http://localhost:8770/api/youtube/callback")
    url, _ = flow.authorization_url(access_type="offline", prompt="consent")
    return url


def exchange(code: str):
    from google_auth_oauthlib.flow import Flow
    flow = Flow.from_client_config(
        _client_config(), SCOPES,
        redirect_uri="http://localhost:8770/api/youtube/callback")
    flow.fetch_token(code=code)
    TOKEN.write_text(flow.credentials.to_json())


def add_to_playlist(title: str, artist: str, playlist_name: str) -> bool:
    """Cria ou reaproveita a playlist privada e insere o primeiro resultado."""
    if not TOKEN.exists():
        return False
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    yt = build("youtube", "v3",
               credentials=Credentials.from_authorized_user_file(str(TOKEN), SCOPES))

    pid = None
    for pl in yt.playlists().list(part="id,snippet", mine=True,
                                  maxResults=50).execute().get("items", []):
        if pl["snippet"]["title"] == playlist_name:
            pid = pl["id"]
            break
    if not pid:
        pid = yt.playlists().insert(part="snippet,status", body={
            "snippet": {"title": playlist_name,
                        "description": "OuveTag — download offline"},
            "status": {"privacyStatus": "private"}}).execute()["id"]

    found = yt.search().list(part="snippet", q=f"{artist} {title} audio",
                             type="video", maxResults=1).execute().get("items", [])
    if not found:
        return False
    yt.playlistItems().insert(part="snippet", body={"snippet": {
        "playlistId": pid,
        "resourceId": {"kind": "youtube#video",
                       "videoId": found[0]["id"]["videoId"]}}}).execute()
    return True
