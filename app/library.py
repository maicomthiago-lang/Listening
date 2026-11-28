import sqlite3, time
from pathlib import Path
from datetime import datetime
from contextlib import contextmanager

DB = Path(__file__).parent.parent / "ouvetag.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS candidates(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  key TEXT NOT NULL,
  title TEXT NOT NULL,
  artist TEXT NOT NULL,
  album TEXT DEFAULT '',
  cover TEXT DEFAULT '',
  year TEXT DEFAULT '',
  confidence REAL DEFAULT 0,
  source TEXT DEFAULT '',
  trigger TEXT DEFAULT 'manual',
  created_at REAL NOT NULL,
  folder TEXT DEFAULT '',
  yt_url TEXT DEFAULT '',
  status TEXT DEFAULT 'pending'
);
CREATE INDEX IF NOT EXISTS idx_key ON candidates(key);
"""


@contextmanager
def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    try:
        with c:
            yield c
    finally:
        c.close()


def init():
    with conn() as c:
        c.executescript(SCHEMA)


def add(m, trigger="manual") -> int:
    with conn() as c:
        cur = c.execute(
            "INSERT INTO candidates(key,title,artist,album,cover,year,confidence,source,trigger,created_at)"
            " VALUES(?,?,?,?,?,?,?,?,?,?)",
            (m.key, m.title, m.artist, m.album, m.cover, m.year,
             m.confidence, m.source, trigger, time.time()))
        return cur.lastrowid


def recent_duplicate(key: str, minutes: int) -> bool:
    with conn() as c:
        row = c.execute(
            "SELECT 1 FROM candidates WHERE key=? AND created_at > ? LIMIT 1",
            (key, time.time() - minutes * 60)).fetchone()
        return row is not None


def get(cid: int):
    with conn() as c:
        return c.execute("SELECT * FROM candidates WHERE id=?", (cid,)).fetchone()


def all_rows(limit=60):
    with conn() as c:
        return c.execute(
            "SELECT * FROM candidates ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()


def mark_folder(cid: int, folder: str):
    with conn() as c:
        c.execute("UPDATE candidates SET folder=?, status='saved' WHERE id=?", (folder, cid))


def mark_failed(cid: int):
    with conn() as c:
        c.execute("UPDATE candidates SET status='failed' WHERE id=?", (cid,))


def set_yt(cid: int, url: str):
    with conn() as c:
        c.execute("UPDATE candidates SET yt_url=? WHERE id=?", (url, cid))


def clear():
    with conn() as c:
        c.execute("DELETE FROM candidates")


def as_dict(row) -> dict:
    return {
        "id": row["id"], "title": row["title"], "artist": row["artist"],
        "album": row["album"], "cover": row["cover"], "year": row["year"],
        "confidence": row["confidence"], "source": row["source"],
        "folder": row["folder"],
        "time": datetime.fromtimestamp(row["created_at"]).strftime("%H:%M"),
    }
