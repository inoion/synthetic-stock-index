"""SQLite layer. raw_pages keeps every response; it is never deleted."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .settings import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS raw_pages (
    id          INTEGER PRIMARY KEY,
    job_key     TEXT NOT NULL,          -- phase|site|kind|keyword|variant|page
    phase       TEXT NOT NULL,          -- verify / pilot / full
    site        TEXT NOT NULL,
    kind        TEXT NOT NULL,          -- count / top100
    keyword     TEXT NOT NULL,
    variant     TEXT NOT NULL,          -- e.g. all__any, exclude__any, all__photo
    page        INTEGER NOT NULL DEFAULT 1,
    url         TEXT NOT NULL,          -- target URL exactly as requested (no API key)
    option      TEXT NOT NULL,          -- ScrapeOps option set, e.g. plain, premium=level_1
    country     TEXT,
    fetched_at  TEXT NOT NULL,
    status      INTEGER,                -- HTTP status from the proxy (NULL = transport error)
    credits     REAL NOT NULL DEFAULT 0,
    raw_path    TEXT,                   -- gzipped body under data/raw/
    bytes       INTEGER,
    error       TEXT,
    valid       INTEGER                 -- 1 usable page, 0 billed but unusable (wall), NULL not checked
);
CREATE INDEX IF NOT EXISTS ix_raw_job ON raw_pages(job_key, status);

CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);

CREATE TABLE IF NOT EXISTS usage_snapshots (
    id INTEGER PRIMARY KEY, taken_at TEXT, label TEXT,
    used_api_credits REAL, plan_api_credits REAL
);

CREATE TABLE IF NOT EXISTS site_options (
    site TEXT PRIMARY KEY, option TEXT NOT NULL, decided_at TEXT, note TEXT
);

CREATE TABLE IF NOT EXISTS counts (
    raw_page_id INTEGER PRIMARY KEY REFERENCES raw_pages(id),
    phase TEXT, keyword TEXT, category TEXT, site TEXT,
    variant TEXT,      -- all / exclude
    content TEXT,      -- any / photo
    total INTEGER,     -- NULL = parse failure
    ai_share REAL,     -- filled on the 'all' row once both variants exist
    parse_error TEXT
);
CREATE INDEX IF NOT EXISTS ix_counts ON counts(site, keyword, content, variant);

CREATE TABLE IF NOT EXISTS top100 (
    phase TEXT, keyword TEXT, site TEXT, position INTEGER,
    asset_id TEXT, ai_flag INTEGER, raw_page_id INTEGER,
    PRIMARY KEY (phase, keyword, site, position)
);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=60)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    cols = {r[1] for r in con.execute("PRAGMA table_info(raw_pages)")}
    if "valid" not in cols:  # migrate DBs created before the column existed
        con.execute("ALTER TABLE raw_pages ADD COLUMN valid INTEGER")
        con.commit()
    return con


def add_credits(con: sqlite3.Connection, credits: float) -> float:
    row = con.execute("SELECT v FROM meta WHERE k='credits_total'").fetchone()
    total = (float(row[0]) if row else 0.0) + credits
    con.execute("INSERT OR REPLACE INTO meta(k, v) VALUES('credits_total', ?)", (str(total),))
    return total


def credits_total(con: sqlite3.Connection) -> float:
    row = con.execute("SELECT v FROM meta WHERE k='credits_total'").fetchone()
    return float(row[0]) if row else 0.0


def is_done(con: sqlite3.Connection, job_key: str) -> bool:
    """Resumability: done once a 404 or a usable 200 (valid is not 0) is stored."""
    return con.execute(
        "SELECT 1 FROM raw_pages WHERE job_key=? AND (status=404 OR (status=200 AND COALESCE(valid,1)=1)) LIMIT 1",
        (job_key,)
    ).fetchone() is not None


def site_option(con: sqlite3.Connection, site: str) -> str | None:
    row = con.execute("SELECT option FROM site_options WHERE site=?", (site,)).fetchone()
    return row[0] if row else None


def set_site_option(con: sqlite3.Connection, site: str, option: str, note: str = "") -> None:
    con.execute(
        "INSERT OR REPLACE INTO site_options(site, option, decided_at, note) VALUES(?,?,?,?)",
        (site, option, now(), note),
    )
    con.commit()
