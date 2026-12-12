"""One-off probe: fetch given URLs for a site with a given ScrapeOps option (stored in raw layer, phase=probe).
Usage: python scripts/probe.py <site> <option> <label> <url> [<label> <url> ...]"""
import asyncio, re, sys
sys.path.insert(0, ".")
from ssi import db
from ssi.proxy import Job, Proxy
from ssi.settings import load_settings
from ssi.sites import load_site
from ssi.pipeline import looks_ok

async def main(site, option, pairs):
    s = load_site(site); con = db.connect(); p = Proxy(load_settings(), con)
    jobs = [Job("probe", site, "count", "probe", label, url) for label, url in pairs]
    rs = await asyncio.gather(*(p.fetch(j, option) for j in jobs)); await p.close()
    for r in rs:
        ok, why = looks_ok(s, r.status, r.body)
        print(f"{r.job.variant:30} id={r.raw_page_id} {why} | cr={r.credits}")
    print(f"credits_total: {db.credits_total(con):.1f}")

a = sys.argv[1:]
asyncio.run(main(a[0], a[1], list(zip(a[2::2], a[3::2]))))
