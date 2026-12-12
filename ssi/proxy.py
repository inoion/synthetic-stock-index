"""ScrapeOps Proxy API client: concurrency cap, retries, credit accounting, raw storage.

Docs checked 2026-12-11 (scrapeops.io/docs/web-scraping-proxy-api-aggregator/):
- GET https://proxy.scrapeops.io/v1/?api_key=..&url=..
- options: premium=level_1|2|3, residential=true, render_js=true, bypass=<level>, country=us
- only 200 and 404 are billed; the API retries up to 2 min, so client timeout >= 120 s
- no credit header, so credits come from the documented cost table below and are
  checked against the account usage endpoint.
"""
from __future__ import annotations

import asyncio
import gzip
import hashlib
import random
from dataclasses import dataclass
from pathlib import Path

import httpx

from . import db
from .settings import RAW, Settings

ENDPOINT = "https://proxy.scrapeops.io/v1/"
USAGE_ENDPOINT = "https://backend.scrapeops.io/v1/proxy/account/usage"
COUNTRY = "us"
CLIENT_TIMEOUT = 150.0
RETRY_STATUSES = {429, 500, 502, 503, 504}
BILLED_STATUSES = {200, 404}

# name -> (extra query params, documented credit cost per successful request)
OPTIONS: dict[str, tuple[dict[str, str], float]] = {
    "plain": ({}, 1),
    "premium=level_1": ({"premium": "level_1"}, 1.5),
    "premium=level_2": ({"premium": "level_2"}, 3),
    "premium=level_3": ({"premium": "level_3"}, 6),
    "residential": ({"residential": "true"}, 10),
    "render_js": ({"render_js": "true"}, 10),
    "bypass=generic_level_1": ({"bypass": "generic_level_1"}, 10),
    "bypass=cloudflare_level_1": ({"bypass": "cloudflare_level_1"}, 10),
    "residential+render_js": ({"residential": "true", "render_js": "true"}, 25),
    "bypass=generic_level_2": ({"bypass": "generic_level_2"}, 25),
    "bypass=cloudflare_level_2": ({"bypass": "cloudflare_level_2"}, 25),
    "bypass=perimeterx": ({"bypass": "perimeterx"}, 25),
    "bypass=datadome": ({"bypass": "datadome"}, 40),
}

# Cheapest first. Phase 1 walks this ladder per site and stops at the first option that works.
DEFAULT_LADDER = [
    "plain",
    "premium=level_1",
    "premium=level_2",
    "residential",
    "render_js",
    "bypass=generic_level_1",
    "residential+render_js",
    "bypass=generic_level_2",
]


def credit_cost(option: str, status: int | None) -> float:
    if status not in BILLED_STATUSES:
        return 0.0
    return OPTIONS[option][1]


def scrub(text: str, secret: str) -> str:
    return text.replace(secret, "***") if secret else text


@dataclass
class Job:
    phase: str
    site: str
    kind: str
    keyword: str
    variant: str
    url: str
    page: int = 1

    @property
    def key(self) -> str:
        return f"{self.phase}|{self.site}|{self.kind}|{self.keyword}|{self.variant}|{self.page}"


@dataclass
class Result:
    job: Job
    raw_page_id: int
    status: int | None
    body: str | None
    option: str
    credits: float
    error: str | None = None


def _save_raw(job: Job, body: bytes, fetched_at: str) -> Path:
    h = hashlib.sha1(f"{job.key}|{fetched_at}".encode()).hexdigest()[:16]
    p = RAW / job.phase / job.site / f"{h}.html.gz"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(gzip.compress(body))
    return p


def read_raw(path: str | Path) -> str:
    return gzip.decompress(Path(path).read_bytes()).decode("utf-8", errors="replace")


class Proxy:
    def __init__(self, settings: Settings, con, max_tries: int = 3):
        self.s = settings
        self.con = con
        self.sem = asyncio.Semaphore(settings.concurrency)
        self.max_tries = max_tries
        self.lock = asyncio.Lock()
        self.client = httpx.AsyncClient(timeout=CLIENT_TIMEOUT, follow_redirects=True)

    async def close(self):
        await self.client.aclose()

    async def usage(self) -> dict:
        r = await self.client.get(USAGE_ENDPOINT, params={"api_key": self.s.api_key}, timeout=30)
        r.raise_for_status()
        j = r.json()
        return j.get("results", j)

    async def snapshot(self, label: str) -> dict | None:
        try:
            u = await self.usage()
        except Exception as e:  # noqa: BLE001
            print(f"[usage] could not read usage endpoint: {scrub(type(e).__name__, self.s.api_key)}")
            return None
        self.con.execute(
            "INSERT INTO usage_snapshots(taken_at,label,used_api_credits,plan_api_credits) VALUES(?,?,?,?)",
            (db.now(), label, u.get("used_api_credits"), u.get("plan_api_credits")),
        )
        self.con.commit()
        return u

    async def fetch(self, job: Job, option: str, validate=None) -> Result:
        """Fetch with retries. Every billed attempt (200/404) is stored and counted, so a billed
        bot-wall page is in the ledger too. validate(body)->(ok, reason) marks a 200 as usable;
        an unusable 200 is retried like a 5xx."""
        params = {"api_key": self.s.api_key, "url": job.url, "country": COUNTRY}
        params.update(OPTIONS[option][0])
        res = None
        for attempt in range(1, self.max_tries + 1):
            async with self.sem:
                try:
                    r = await self.client.get(ENDPOINT, params=params)
                    status, body, err = r.status_code, r.content, None
                except httpx.HTTPError as e:
                    status, body, err = None, None, scrub(f"{type(e).__name__}: {e}", self.s.api_key)
            valid = None
            if status == 200 and validate is not None:
                ok, why = validate(body.decode("utf-8", errors="replace"))
                valid = int(ok)
                if not ok:
                    err = f"invalid page: {why}"
            last = attempt == self.max_tries
            retry = status in RETRY_STATUSES or status is None or valid == 0
            if status in BILLED_STATUSES or last or not retry or status in (401, 403):
                res = await self._store(job, option, status, body, err, valid)
            if status in (401, 403) or not retry:
                break  # done, or out of credits / bad key (retrying will not help)
            if not last:
                await asyncio.sleep(2 ** attempt + random.random())
        return res

    async def _store(self, job, option, status, body, err, valid=None) -> Result:
        fetched_at = db.now()
        credits = credit_cost(option, status)
        raw_path = str(_save_raw(job, body, fetched_at)) if body else None
        async with self.lock:
            cur = self.con.execute(
                """INSERT INTO raw_pages(job_key,phase,site,kind,keyword,variant,page,url,option,country,
                   fetched_at,status,credits,raw_path,bytes,error,valid) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (job.key, job.phase, job.site, job.kind, job.keyword, job.variant, job.page, job.url,
                 option, COUNTRY, fetched_at, status, credits, raw_path, len(body) if body else 0, err, valid),
            )
            db.add_credits(self.con, credits)
            self.con.commit()
        text = body.decode("utf-8", errors="replace") if body else None
        return Result(job, cur.lastrowid, status, text, option, credits, err)
