"""Print the AI share for every keyword of the `full` run (handy after a small test run).

Usage, from the project root: python scripts/show_results.py
"""
import sqlite3

con = sqlite3.connect("data/ssi.sqlite")
print(f"{'keyword':18}{'site':12}{'photos?':8}{'all results':>13}{'AI filter result':>26}{'flagged as AI':>15}")
rows = con.execute("""
  select a.keyword, a.site, a.content, a.total, e.variant, e.total, a.ai_share
  from counts a join counts e
    on e.phase = a.phase and e.site = a.site and e.keyword = a.keyword and e.content = a.content
   and e.variant in ('exclude', 'only')
  where a.phase = 'full' and a.variant = 'all' and a.ai_share is not null
  order by a.keyword, a.site, a.content""")
for kw, site, content, total, mode, filtered, share in rows:
    label = "AI excluded" if mode == "exclude" else "AI only"
    print(f"{kw:18}{site:12}{'yes' if content == 'photo' else 'no':8}{total:>13,}"
          f"{label + ' ' + format(filtered, ','):>26}{share:>15.1%}")
n, used = con.execute("select count(*), coalesce(sum(credits), 0) from raw_pages").fetchone()
print(f"requests: {n} | credits used: {used}")
