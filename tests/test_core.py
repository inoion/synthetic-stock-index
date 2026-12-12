import asyncio
import gzip

import httpx
import pytest

from ssi import db, proxy, settings
from ssi.keywords import REQUIRED, build
from ssi.proxy import Job, Proxy, credit_cost, scrub
from ssi.sites import Site, load_site, to_int

FAKE_KEY = "TESTKEY_should_never_appear"


def test_to_int():
    assert to_int("1,234,567") == 1234567
    assert to_int("1.234.567") == 1234567
    assert to_int("2.5M") == 2_500_000
    assert to_int("12k") == 12_000
    assert to_int("abc") is None


def test_credit_cost_only_billed_statuses():
    assert credit_cost("plain", 200) == 1
    assert credit_cost("premium=level_1", 404) == 1.5
    assert credit_cost("residential+render_js", 200) == 25
    for s in (None, 400, 401, 403, 429, 500):
        assert credit_cost("render_js", s) == 0


def test_scrub():
    assert FAKE_KEY not in scrub(f"error at ...api_key={FAKE_KEY}&url=x", FAKE_KEY)


def test_concurrency_capped_at_50(monkeypatch):
    monkeypatch.setenv("SCRAPEOPS_API_KEY", FAKE_KEY)
    monkeypatch.setenv("SCRAPEOPS_CONCURRENCY", "200")
    s = settings.load_settings()
    assert s.concurrency == 50
    assert FAKE_KEY not in repr(s)


def test_adobe_url_sets_filter_explicitly_both_variants():
    s = load_site("adobe")
    a, e = s.url("business meeting", "all"), s.url("business meeting", "exclude")
    assert "filters%5Bgentech%5D=all" in a and "filters%5Bgentech%5D=exclude" in e
    assert "k=business+meeting" in a


def test_slug_styles():
    s = Site("x", {"url": "https://x/{slug}.html", "slug_style": "underscore", "variant_params": {"all": {}}})
    assert s.url("healthy food") == "https://x/healthy_food.html"


def test_keywords():
    df = build()
    assert len(df) == 1000 and df["keyword"].is_unique
    assert df.groupby("category").size().eq(100).all()
    assert df["depth"].sum() == 200 and df[df.depth == 1].groupby("category").size().eq(20).all()
    assert set(REQUIRED) <= set(df["keyword"])
    assert set(REQUIRED) <= set(df[df.depth == 1]["keyword"])


@pytest.fixture
def tmpenv(tmp_path, monkeypatch):
    monkeypatch.setattr(proxy, "RAW", tmp_path / "raw")
    con = db.connect(tmp_path / "t.sqlite")
    return con


def _mock_proxy(con, handler):
    p = Proxy(settings.Settings(api_key=FAKE_KEY, concurrency=5), con, max_tries=3)
    p.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return p


def test_fetch_retries_counts_credits_and_never_stores_key(tmpenv, monkeypatch):
    monkeypatch.setattr(proxy.asyncio, "sleep", lambda *_, _s=asyncio.sleep: _s(0))
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        assert req.url.params["country"] == "us" and req.url.params["premium"] == "level_1"
        return httpx.Response(500 if calls["n"] < 3 else 200, text="<html>ok</html>")

    async def go():
        p = _mock_proxy(tmpenv, handler)
        r = await p.fetch(Job("pilot", "adobe", "count", "kw", "all__any", "https://t/?k=kw"), "premium=level_1")
        await p.close()
        return r

    r = asyncio.run(go())
    assert calls["n"] == 3 and r.status == 200 and r.credits == 1.5
    assert db.credits_total(tmpenv) == 1.5
    assert db.is_done(tmpenv, "pilot|adobe|count|kw|all__any|1")
    row = tmpenv.execute("SELECT * FROM raw_pages").fetchone()
    assert FAKE_KEY not in " ".join(str(v) for v in tuple(row))
    assert gzip.decompress(open(row["raw_path"], "rb").read()) == b"<html>ok</html>"


def test_failed_request_not_billed_and_not_done(tmpenv, monkeypatch):
    monkeypatch.setattr(proxy.asyncio, "sleep", lambda *_, _s=asyncio.sleep: _s(0))

    async def go():
        p = _mock_proxy(tmpenv, lambda req: httpx.Response(500))
        await p.fetch(Job("pilot", "s", "count", "kw", "all__any", "https://t"), "plain")
        await p.close()

    asyncio.run(go())
    assert db.credits_total(tmpenv) == 0
    assert not db.is_done(tmpenv, "pilot|s|count|kw|all__any|1")


def test_billed_wall_is_stored_counted_and_retried(tmpenv, monkeypatch):
    monkeypatch.setattr(proxy.asyncio, "sleep", lambda *_, _s=asyncio.sleep: _s(0))
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        return httpx.Response(200, text="WALL" if calls["n"] == 1 else "<html>count 5</html>")

    async def go():
        p = _mock_proxy(tmpenv, handler)
        r = await p.fetch(Job("pilot", "s", "count", "kw", "all__any", "https://t"), "plain",
                          validate=lambda b: ("count" in b, "no count"))
        await p.close()
        return r

    r = asyncio.run(go())
    assert calls["n"] == 2 and r.error is None
    rows = tmpenv.execute("SELECT status, valid, credits FROM raw_pages ORDER BY id").fetchall()
    assert [tuple(x) for x in rows] == [(200, 0, 1.0), (200, 1, 1.0)]
    assert db.credits_total(tmpenv) == 2
    assert db.is_done(tmpenv, "pilot|s|count|kw|all__any|1")


def test_is_done_false_for_wall_only(tmpenv):
    tmpenv.execute("INSERT INTO raw_pages(job_key,phase,site,kind,keyword,variant,page,url,option,fetched_at,status,valid) "
                   "VALUES('k','pilot','s','count','kw','all__any',1,'u','plain','t',200,0)")
    assert not db.is_done(tmpenv, "k")


def test_parse_shares_and_top100_dedupe(tmpenv, monkeypatch, tmp_path):
    from ssi import pipeline
    from ssi.sites import Site

    def site(name, ai_variant, cards):
        return Site(name, {"url": "https://x", "variant_params": {"all": {}, ai_variant: {"f": "1"}},
                           "page_size": 2, "count": {"regex": [r"total=(\d+)"]}, "cards": cards})
    cards = {"json_regex": r'\{"id":(?P<id>\d+),"ai":(?P<ai>true|false)\}'}
    sites = [site("exsite", "exclude", cards), site("onlysite", "only", None)]
    monkeypatch.setattr(pipeline, "all_sites", lambda enabled_only=True: sites)
    monkeypatch.setattr(pipeline, "load_keywords", lambda: None)
    pages = [
        ("exsite", "count", "all__any", 1, 'total=200 {"id":1,"ai":true}{"id":2,"ai":false}'),
        ("exsite", "count", "exclude__any", 1, "total=150"),
        ("exsite", "top100", "all__any", 2, '{"id":2,"ai":false}{"id":3,"ai":true}'),
        ("onlysite", "count", "all__any", 1, "total=400"),
        ("onlysite", "count", "only__any", 1, "total=100"),
    ]
    for i, (s, kind, v, pg, body) in enumerate(pages):
        f = tmp_path / f"{i}.gz"
        f.write_bytes(gzip.compress(body.encode()))
        tmpenv.execute("INSERT INTO raw_pages(job_key,phase,site,kind,keyword,variant,page,url,option,fetched_at,status,raw_path,valid) "
                       "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,1)", (f"k{i}", "pilot", s, kind, "kw", v, pg, "u", "plain", "t", 200, str(f)))
    pipeline.parse_phase(tmpenv, "pilot")
    share = dict(tmpenv.execute("SELECT site, ai_share FROM counts WHERE variant='all'").fetchall())
    assert share == {"exsite": 0.25, "onlysite": 0.25}
    top = tmpenv.execute("SELECT position, asset_id, ai_flag FROM top100 WHERE site='exsite' ORDER BY position").fetchall()
    assert [tuple(r) for r in top] == [(1, "1", 1), (2, "2", 0), (3, "3", 1)]
