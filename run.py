"""Synthetic Stock Index CLI.

  python run.py usage                      # account credit usage (key never printed)
  python run.py verify [--sites a b] [--max-cost 10]
  python run.py keywords
  python run.py pilot
  python run.py estimate
  python run.py estimate [--sites a b] [--depth-only]
  python run.py full --approved [--sites a b]   # refuses without --approved
  python run.py library [--sites a b]        # whole-library totals (empty keyword)
  python run.py parse --phase pilot|full|verify
  python run.py analyse --phase full
"""
from __future__ import annotations

import argparse
import asyncio
import sys

from ssi import db
from ssi.proxy import OPTIONS, Proxy
from ssi.settings import load_settings

PILOT_KW = 20
PILOT_DEPTH_KW = 5


async def _with_proxy(fn):
    s = load_settings()
    con = db.connect()
    p = Proxy(s, con)
    try:
        return await fn(p, con)
    finally:
        await p.close()


def cmd_usage(_):
    async def go(p, con):
        u = await p.snapshot("manual")
        if u:
            print({k: u.get(k) for k in ("plan_api_credits", "used_api_credits", "plan_max_concurrency", "active_concurrency")})
        print(f"local credits_total: {db.credits_total(con):.1f}")
    asyncio.run(_with_proxy(go))


def cmd_verify(a):
    from ssi.pipeline import parse_phase, site_list, verify_site

    async def go(p, con):
        await p.snapshot("verify:start")
        for s in site_list(a.sites):
            print(f"[verify] {s.name}")
            res = await verify_site(p, s, max_cost=a.max_cost)
            print(f"  -> option: {res['option']}")
        await p.snapshot("verify:end")
        parse_phase(con, "verify")
        print(f"credits_total: {db.credits_total(con):.1f}")
    asyncio.run(_with_proxy(go))


def cmd_keywords(_):
    from ssi.keywords import write_keywords
    write_keywords()


def _pilot_sets():
    from ssi.pipeline import load_keywords
    kw = load_keywords()
    if kw is None:
        sys.exit("data/keywords.csv missing: run `python run.py keywords`")
    pilot = kw.groupby("category", group_keys=False).head(2).head(PILOT_KW)
    depth = kw[kw["depth"] == 1].groupby("category").head(1)["keyword"].head(PILOT_DEPTH_KW).tolist()
    return kw, pilot, depth


def cmd_pilot(_):
    from ssi.pipeline import build_jobs, parse_phase, run_jobs, site_list

    _, pilot, depth = _pilot_sets()

    async def go(p, con):
        await p.snapshot("pilot:start")
        jobs = build_jobs("pilot", site_list(None), pilot, depth)
        await run_jobs(p, jobs)
        await p.snapshot("pilot:end")
        parse_phase(con, "pilot")
        print(f"credits_total: {db.credits_total(con):.1f}")
    asyncio.run(_with_proxy(go))
    cmd_estimate(argparse.Namespace(sites=None, depth_only=False))


def cmd_estimate(a):
    """Full-run cost = jobs per site x credits per request seen in the pilot (+15% retry margin)."""
    from ssi.pipeline import build_jobs, site_list

    kw, _, _ = _pilot_sets()
    depth = kw[kw["depth"] == 1]["keyword"].tolist()
    if getattr(a, "depth_only", False):
        kw = kw[kw["depth"] == 1]
    con = db.connect()
    jobs = build_jobs("full", site_list(getattr(a, "sites", None)), kw, depth)
    total = 0.0
    print(f"{'site':14}{'option':26}{'cr/req (pilot)':>15}{'jobs':>8}{'credits':>12}")
    for site in sorted({j.site for j in jobs}):
        n = sum(1 for j in jobs if j.site == site)
        row = con.execute(
            "SELECT AVG(credits), COUNT(*), option FROM raw_pages WHERE phase='pilot' AND site=? AND status IN (200,404)",
            (site,)).fetchone()
        opt = db.site_option(con, site) or "?"
        cpr = row[0] if row[0] is not None else OPTIONS.get(opt, (None, 1))[1]
        # failed attempts cost 0 but retries add billed duplicates rarely: add 15% margin
        cost = n * cpr * 1.15
        total += cost
        print(f"{site:14}{opt:26}{cpr:>15.2f}{n:>8}{cost:>12,.0f}")
    print(f"{'TOTAL (incl. 15% margin)':<63}{total:>12,.0f}")
    print(f"credits used so far: {db.credits_total(con):,.1f}")


def cmd_full(a):
    if not a.approved:
        sys.exit("Full run needs explicit approval: run `python run.py estimate`, get approval, then `full --approved`.")
    from ssi.pipeline import build_jobs, parse_phase, run_jobs, site_list

    kw, _, _ = _pilot_sets()
    depth = kw[kw["depth"] == 1]["keyword"].tolist()
    if a.depth_only:
        kw = kw[kw["depth"] == 1]

    async def go(p, con):
        await p.snapshot("full:start")
        jobs = build_jobs("full", site_list(a.sites), kw, depth)
        names = sorted({j.site for j in jobs})
        print(f"[full] sites={names} jobs={len(jobs)} depth_only={a.depth_only} "
              f"max_credits={a.max_credits} min_valid={a.min_valid}")
        start_id = con.execute("SELECT COALESCE(MAX(id),0) FROM raw_pages").fetchone()[0]
        q = ",".join("?" * len(names))
        task = asyncio.ensure_future(run_jobs(p, jobs))
        stop = None
        while not task.done():
            await asyncio.wait([task], timeout=5)
            cr, n200, ok = con.execute(
                f"SELECT COALESCE(SUM(credits),0), SUM(status=200), SUM(status=200 AND COALESCE(valid,1)=1) "
                f"FROM raw_pages WHERE id>? AND phase='full' AND site IN ({q})", (start_id, *names)).fetchone()
            if a.max_credits and cr > a.max_credits:
                stop = f"credit cap passed: {cr:.0f} > {a.max_credits}"
            elif n200 and n200 >= 50 and ok / n200 < a.min_valid:
                stop = f"valid-page rate {ok / n200:.1%} < {a.min_valid:.0%} ({ok}/{n200})"
            if stop and not task.done():
                task.cancel()
                print(f"[full] STOPPED: {stop}")
        await p.snapshot("full:end")
        parse_phase(con, "full")
        print(f"credits_total: {db.credits_total(con):.1f}")
    asyncio.run(_with_proxy(go))


def cmd_library(a):
    """Whole-library totals: one empty-keyword search per site x content x filter state."""
    import pandas as pd
    from ssi.pipeline import build_jobs, parse_phase, run_jobs, site_list

    async def go(p, con):
        jobs = build_jobs("library", site_list(a.sites), pd.DataFrame({"keyword": [""]}), [])
        for j in jobs:
            print(f"  {j.site:11} {j.variant:16} {j.url}")
        await run_jobs(p, jobs)
        parse_phase(con, "library")
        for r in con.execute("SELECT site, variant, content, total, parse_error FROM counts WHERE phase='library' ORDER BY 1,3,2"):
            print("  ", tuple(r))
        print(f"credits_total: {db.credits_total(con):.1f}")
    asyncio.run(_with_proxy(go))


def cmd_parse(a):
    from ssi.pipeline import parse_phase
    con = db.connect()
    parse_phase(con, a.phase)
    r = con.execute(
        "SELECT site, COUNT(*), SUM(total IS NOT NULL) FROM counts WHERE phase=? GROUP BY site", (a.phase,)).fetchall()
    for site, n, ok in r:
        print(f"{site:14} {ok}/{n} counts parsed ({100 * ok / n:.1f}%)")
    t = con.execute("SELECT site, COUNT(*), SUM(ai_flag IS NOT NULL) FROM top100 WHERE phase=? GROUP BY site", (a.phase,)).fetchall()
    for site, n, f in t:
        print(f"{site:14} top100 cards {n}, with flag {f}")


def cmd_analyse(a):
    from ssi.analyse import run_analysis
    run_analysis(a.phase)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("usage")
    v = sub.add_parser("verify")
    v.add_argument("--sites", nargs="*")
    v.add_argument("--max-cost", type=float, default=10)
    sub.add_parser("keywords")
    sub.add_parser("pilot")
    e = sub.add_parser("estimate")
    e.add_argument("--sites", nargs="*")
    e.add_argument("--depth-only", action="store_true", help="only the 200-keyword depth subset")
    f = sub.add_parser("full")
    f.add_argument("--approved", action="store_true")
    f.add_argument("--sites", nargs="*")
    f.add_argument("--depth-only", action="store_true", help="only the 200-keyword depth subset")
    f.add_argument("--max-credits", type=float, default=0, help="stop when this run's credits pass this")
    f.add_argument("--min-valid", type=float, default=0.95, help="stop if valid-page rate drops below this")
    lb = sub.add_parser("library")
    lb.add_argument("--sites", nargs="*")
    pa = sub.add_parser("parse")
    pa.add_argument("--phase", default="pilot")
    an = sub.add_parser("analyse")
    an.add_argument("--phase", default="full")
    a = ap.parse_args()
    {"usage": cmd_usage, "verify": cmd_verify, "keywords": cmd_keywords, "pilot": cmd_pilot,
     "estimate": cmd_estimate, "full": cmd_full, "library": cmd_library, "parse": cmd_parse, "analyse": cmd_analyse}[a.cmd](a)


if __name__ == "__main__":
    main()
