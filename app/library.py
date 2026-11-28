import os
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

DATABASE_URL = os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")
if os.getenv("OUVETAG_DB"):
    DB = Path(os.environ["OUVETAG_DB"])
elif os.getenv("VERCEL"):
    # Vercel functions can only write to temporary scratch space.
    DB = Path("/tmp/ouvetag.db")
else:
    DB = Path(__file__).parent.parent / "ouvetag.db"

SQLITE_SCHEMA = """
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

POSTGRES_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS candidates(
      id BIGSERIAL PRIMARY KEY,
      key TEXT NOT NULL,
      title TEXT NOT NULL,
      artist TEXT NOT NULL,
      album TEXT DEFAULT '',
      cover TEXT DEFAULT '',
      year TEXT DEFAULT '',
      confidence DOUBLE PRECISION DEFAULT 0,
      source TEXT DEFAULT '',
      trigger TEXT DEFAULT 'manual',
      created_at DOUBLE PRECISION NOT NULL,
      folder TEXT DEFAULT '',
      yt_url TEXT DEFAULT '',
      status TEXT DEFAULT 'pending'
    )""",
    "CREATE INDEX IF NOT EXISTS idx_key ON candidates(key)",
)


@contextmanager
def conn():
    if DATABASE_URL:
        import psycopg
        from psycopg.rows import dict_row
        c = psycopg.connect(DATABASE_URL, row_factory=dict_row)
    else:
        c = sqlite3.connect(DB)
        c.row_factory = sqlite3.Row
    try:
        with c:
            yield c
    finally:
        c.close()


def _execute(c, query: str, params=()):
    if DATABASE_URL:
        query = query.replace("?", "%s")
    return c.execute(query, params)


def init():
    with conn() as c:
        if DATABASE_URL:
            for statement in POSTGRES_SCHEMA:
                c.execute(statement)
        else:
            c.executescript(SQLITE_SCHEMA)


def add(m, trigger="manual") -> int:
    query = (
        "INSERT INTO candidates(key,title,artist,album,cover,year,confidence,source,trigger,created_at)"
        " VALUES(?,?,?,?,?,?,?,?,?,?)"
    )
    values = (m.key, m.title, m.artist, m.album, m.cover, m.year,
              m.confidence, m.source, trigger, time.time())
    with conn() as c:
        if DATABASE_URL:
            return _execute(c, query + " RETURNING id", values).fetchone()["id"]
        return _execute(c, query, values).lastrowid


def recent_duplicate(key: str, minutes: int) -> bool:
    with conn() as c:
        row = _execute(
            c, "SELECT 1 FROM candidates WHERE key=? AND created_at > ? LIMIT 1",
            (key, time.time() - minutes * 60),
        ).fetchone()
        return row is not None


def get(cid: int):
    with conn() as c:
        return _execute(c, "SELECT * FROM candidates WHERE id=?", (cid,)).fetchone()


def all_rows(limit=60):
    with conn() as c:
        return _execute(
            c, "SELECT * FROM candidates ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()


def mark_folder(cid: int, folder: str):
    with conn() as c:
        _execute(c, "UPDATE candidates SET folder=?, status='saved' WHERE id=?", (folder, cid))


def mark_failed(cid: int):
    with conn() as c:
        _execute(c, "UPDATE candidates SET status='failed' WHERE id=?", (cid,))


def set_yt(cid: int, url: str):
    with conn() as c:
        _execute(c, "UPDATE candidates SET yt_url=? WHERE id=?", (url, cid))


def clear():
    with conn() as c:
        _execute(c, "DELETE FROM candidates")


def as_dict(row) -> dict:
    return {
        "id": row["id"], "title": row["title"], "artist": row["artist"],
        "album": row["album"], "cover": row["cover"], "year": row["year"],
        "confidence": row["confidence"], "source": row["source"],
        "folder": row["folder"],
        "time": datetime.fromtimestamp(row["created_at"]).strftime("%H:%M"),
    }
