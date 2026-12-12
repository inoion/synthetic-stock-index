"""Job building, fetching with escalation (verify only), parsing raw pages into tables."""
from __future__ import annotations

import asyncio
import math
import re

import pandas as pd

from . import db
from .proxy import DEFAULT_LADDER, OPTIONS, Job, Proxy, read_raw
from .settings import DATA
from .sites import Site, all_sites, load_site

VERIFY_KEYWORDS = ["business meeting", "healthy food", "christmas"]


def variant_name(variant: str, content: str) -> str:
    return f"{variant}__{content}"


def split_variant(v: str) -> tuple[str, str]:
    a, b = v.split("__")
    return a, b


WALL_PATTERNS = r"tryOurApi|errorDetails.: .Blocked|bm-verify|px-captcha|captcha-delivery|Just a moment\.\.\.|cf-chl|Access Denied|Pardon Our Interruption|are you a robot|verify you are human"


def looks_ok(site: Site, status: int | None, body: str | None, require_count: bool = False) -> tuple[bool, str]:
    """Is this a real search page? Used to decide whether to escalate the ScrapeOps option.
    Escalation is about getting the page, not about our regex, so the count is optional here."""
    if status != 200 or not body:
        return False, f"status={status}"
    if len(body) < 20_000 and re.search(WALL_PATTERNS, body, flags=re.I):
        return False, f"bot wall ({len(body)} bytes)"
    marker = site.cfg.get("ok_marker")
    if marker and not re.search(marker, body, flags=re.I):
        return False, "ok_marker missing (wrong page?)"
    if require_count and site.parse_count(body) is None:
        return False, "count not parsed"
    n = site.parse_count(body)
    return True, f"ok, {len(body)} bytes, count={n}"


# ---------------- Phase 1 ----------------
async def verify_site(proxy: Proxy, site: Site, max_cost: float = 10, keywords=VERIFY_KEYWORDS) -> dict:
    """Find the cheapest option that returns a parseable page, then fetch every verify page with it."""
    ladder = [o for o in site.cfg.get("ladder", DEFAULT_LADDER) if OPTIONS[o][1] <= max_cost]
    chosen, log = None, []
    probe = Job("verify", site.name, "count", keywords[0], variant_name("all", "any"), site.url(keywords[0]))
    for opt in ladder:
        r = await proxy.fetch(probe, opt)
        ok, why = looks_ok(site, r.status, r.body)
        log.append(f"{opt}: {why} ({r.credits} cr)")
        print(f"  [{site.name}] probe {opt}: {why}")
        if ok:
            chosen = opt
            break
    if not chosen:
        return {"site": site.name, "option": None, "log": log}
    db.set_site_option(proxy.con, site.name, chosen, "; ".join(log))
    jobs = []
    for kw in keywords:
        for content in site.contents:
            for variant in site.variants:
                v = variant_name(variant, content)
                jobs.append(Job("verify", site.name, "count", kw, v, site.url(kw, variant, content)))
    jobs = [j for j in jobs if not db.is_done(proxy.con, j.key)]
    await asyncio.gather(*(proxy.fetch(j, chosen, validate=lambda b: looks_ok(site, 200, b)) for j in jobs))
    return {"site": site.name, "option": chosen, "log": log}


# ---------------- Phase 3/4 ----------------
def build_jobs(phase: str, sites: list[Site], kw: pd.DataFrame, depth_kw: list[str]) -> list[Job]:
    jobs = []
    for s in sites:
        for k in kw["keyword"]:
            for content in s.contents:
                for variant in s.variants:
                    jobs.append(Job(phase, s.name, "count", k, variant_name(variant, content), s.url(k, variant, content)))
        # Page 1 of the top 100 is the 'all__any' count page itself (parsed for cards too),
        # so only fetch extra pages when a page holds fewer than 100 results.
        pages = math.ceil(100 / s.page_size) if s.cfg.get("cards") else 0
        for k in depth_kw:
            for p in range(2, pages + 1):
                jobs.append(Job(phase, s.name, "top100", k, variant_name("all", "any"), s.url(k, "all", "any", p), p))
    return jobs


async def run_jobs(proxy: Proxy, jobs: list[Job], progress_every: int = 200) -> dict:
    todo = [j for j in jobs if not db.is_done(proxy.con, j.key)]
    print(f"  {len(jobs)} jobs, {len(jobs) - len(todo)} already done, {len(todo)} to fetch")
    opts = {s: db.site_option(proxy.con, s) for s in {j.site for j in todo}}
    missing = [s for s, o in opts.items() if not o]
    if missing:
        raise SystemExit(f"No verified ScrapeOps option for {missing}. Run phase 1 first.")
    done = {"n": 0, "ok": 0}

    sites = {s.name: s for s in all_sites(enabled_only=False)}

    def validator(site):
        # count pages must parse; top-100 pages must have cards
        def v(body):
            ok, why = looks_ok(site, 200, body)
            if ok and site.parse_count(body) is None:
                return False, "count not parsed"
            return ok, why
        return v

    async def one(j):
        r = await proxy.fetch(j, opts[j.site], validate=validator(sites[j.site]))
        done["n"] += 1
        done["ok"] += int(r.status == 200 and r.error is None)
        if done["n"] % progress_every == 0:
            print(f"  {done['n']}/{len(todo)} fetched, {done['ok']} ok, credits total {db.credits_total(proxy.con):.1f}")

    await asyncio.gather(*(one(j) for j in todo))
    return done


# ---------------- parsing ----------------
def parse_phase(con, phase: str) -> None:
    """(Re)parse every latest billed raw page of a phase into counts / top100. Safe to rerun."""
    kw = load_keywords()
    cat = dict(zip(kw["keyword"], kw["category"])) if kw is not None else {}
    sites = {s.name: s for s in all_sites(enabled_only=False)}
    rows = con.execute(
        """SELECT * FROM raw_pages WHERE phase=? AND id IN
           (SELECT COALESCE(MAX(CASE WHEN status=200 AND COALESCE(valid,1)=1 THEN id END), MAX(id))
            FROM raw_pages WHERE phase=? GROUP BY job_key)""", (phase, phase)
    ).fetchall()
    con.execute("DELETE FROM counts WHERE phase=?", (phase,))
    con.execute("DELETE FROM top100 WHERE phase=?", (phase,))
    pages: dict[tuple[str, str], list] = {}
    for r in rows:
        site = sites[r["site"]]
        variant, content = split_variant(r["variant"])
        body = read_raw(r["raw_path"]) if r["raw_path"] else ""
        if r["kind"] == "count":
            total, err = None, None
            if r["status"] != 200:
                err = f"status={r['status']} {r['error'] or ''}".strip()
            else:
                total = site.parse_count(body)
                if total is None:
                    err = "count not parsed"
            con.execute(
                "INSERT INTO counts(raw_page_id,phase,keyword,category,site,variant,content,total,parse_error) VALUES(?,?,?,?,?,?,?,?,?)",
                (r["id"], phase, r["keyword"], cat.get(r["keyword"]), r["site"], variant, content, total, err),
            )
        if r["status"] == 200 and (r["kind"] == "top100" or r["variant"] == "all__any"):
            pages.setdefault((r["keyword"], r["site"]), []).append((r["page"], r["id"], body))
    # Top 100: concatenate pages in order, drop repeats (ranking can shift between page requests).
    for (keyword, sname), plist in pages.items():
        seen, pos = set(), 0
        for _, rid, body in sorted(plist, key=lambda x: x[0]):
            for aid, flag in sites[sname].parse_cards(body):
                if aid in seen or pos >= 100:
                    continue
                seen.add(aid)
                pos += 1
                con.execute("INSERT OR REPLACE INTO top100 VALUES(?,?,?,?,?,?,?)",
                            (phase, keyword, sname, pos, aid, flag, rid))
    # ai_share on the 'all' row:
    #   exclude method: (total - excluded) / total ;  only method (Dreamstime): only / total
    con.execute(
        """UPDATE counts SET ai_share = (
             SELECT CASE WHEN counts.total > 0 AND e.total IS NOT NULL THEN
                      CASE e.variant WHEN 'exclude' THEN (counts.total - e.total) * 1.0 / counts.total
                                     WHEN 'only' THEN e.total * 1.0 / counts.total END END
             FROM counts e WHERE e.phase=counts.phase AND e.site=counts.site AND e.keyword=counts.keyword
               AND e.content=counts.content AND e.variant IN ('exclude','only'))
           WHERE phase=? AND variant='all'""", (phase,))
    con.commit()


def load_keywords() -> pd.DataFrame | None:
    p = DATA / "keywords.csv"
    return pd.read_csv(p) if p.exists() else None


def site_list(names: list[str] | None) -> list[Site]:
    return [load_site(n) for n in names] if names else all_sites()
