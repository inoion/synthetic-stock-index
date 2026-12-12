"""Settings loaded from .env. The API key is never printed or logged."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"
DB_PATH = DATA / "ssi.sqlite"
SITES_DIR = ROOT / "sites"

# Hard ceiling: other projects share this ScrapeOps account.
MAX_CONCURRENCY = 50


@dataclass(frozen=True)
class Settings:
    api_key: str
    concurrency: int

    def __repr__(self) -> str:  # keep the key out of tracebacks and logs
        return f"Settings(api_key=<redacted>, concurrency={self.concurrency})"


def load_settings(require_key: bool = True) -> Settings:
    load_dotenv(ROOT / ".env", override=False)
    key = os.environ.get("SCRAPEOPS_API_KEY", "").strip()
    if require_key and not key:
        raise SystemExit("SCRAPEOPS_API_KEY is empty. Put it in .env (see .env.example).")
    try:
        conc = int(os.environ.get("SCRAPEOPS_CONCURRENCY", "50"))
    except ValueError:
        conc = 50
    conc = max(1, min(conc, MAX_CONCURRENCY))
    return Settings(api_key=key, concurrency=conc)
