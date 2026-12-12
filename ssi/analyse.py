"""Phase 5/6 analysis: tables, QA sample, charts. Reads the SQLite DB built by parse_phase.

Rules (agreed with the project owner):
- Every cross-site comparison uses the SAME 200-keyword depth subset for every site.
- Adobe + Dreamstime on all 1,000 keywords is a separate, larger-sample table.
- Headline numbers use the photos-only cut (every kept site has one).
- Dreamstime share = AI-only / total (its exclude filter is not URL-settable).
- Vecteezy covers FREE PHOTOS ONLY.
- Every share is a LOWER BOUND: it counts only assets the site itself flags as AI.
"""
from __future__ import annotations

import datetime as dt
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from . import db  # noqa: E402
from .pipeline import load_keywords  # noqa: E402
from .settings import ROOT  # noqa: E402

RESULTS = ROOT / "results"
QA = ROOT / "qa"
CHARTS = RESULTS / "charts"

SITE_ORDER = ["adobe", "freepik", "dreamstime", "vecteezy"]
SITE_LABEL = {
    "adobe": "Adobe Stock",
    "freepik": "Freepik",
    "dreamstime": "Dreamstime*",
    "vecteezy": "Vecteezy (free photos only)",
}
METHOD = {
    "adobe": "(all - exclude AI) / all; filters[gentech] set explicitly in both",
    "freepik": "(all - ai=excluded) / all",
    "dreamstime": "AI-only (s_onlyai=y) / all",
    "vecteezy": "(all - not_ai_generated) / all; free photos only",
}
# Fixed categorical order (reference palette, light mode): colour follows the site, never its rank.
COLOR = {"adobe": "#257de0", "freepik": "#00b894", "dreamstime": "#f47230", "vecteezy": "#f2a600"}
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"

KNESCHKE = {  # Robert Kneschke via PetaPixel, Adobe Stock library-wide, 8 April 2025
    "share": 0.4785, "ai": 313_000_000, "other": 342_000_000, "date": "2025-04-08",
}
LOWER = "Lower bound: counts only assets the site itself flags as AI."


# Fetch dates of the stored data (not the date the analysis is re-run).
FETCH_DATE = "11 Dec 2026"          # keyword runs and library totals
IMAGES_FETCH_DATE = "12 Dec 2026"   # Adobe images-only library count


def _today() -> str:
    return FETCH_DATE


def _source(extra: str = "", date: str = FETCH_DATE) -> str:
    s = f"Source: Synthetic Stock Index, public search pages fetched {date} (US). {LOWER}"
    return s + (f"\n{extra}" if extra else "")


# ---------------------------------------------------------------- data
def load(con, phase: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    kw = load_keywords()
    counts = pd.read_sql_query("SELECT c.*, r.url FROM counts c JOIN raw_pages r ON r.id=c.raw_page_id WHERE c.phase=?",
                               con, params=(phase,))
    top = pd.read_sql_query("SELECT * FROM top100 WHERE phase=?", con, params=(phase,))
    return kw, counts, top


def shares(counts: pd.DataFrame) -> pd.DataFrame:
    """One row per site x keyword x content: total, filtered total, ai_share."""
    a = counts[counts.variant == "all"][["site", "keyword", "category", "content", "total", "ai_share"]]
    f = counts[counts.variant != "all"][["site", "keyword", "content", "variant", "total"]].rename(
        columns={"total": "filtered_total", "variant": "filter_variant"})
    out = a.merge(f, on=["site", "keyword", "content"], how="left")
    out["ai_count"] = out.apply(
        lambda r: (r.total - r.filtered_total) if r.filter_variant == "exclude" else r.filtered_total, axis=1)
    return out


def summarise(df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    def agg(g):
        ok = g.dropna(subset=["ai_share"])
        return pd.Series({
            "keywords": len(g),
            "keywords_with_share": len(ok),
            "median_share": ok.ai_share.median(),
            "p25_share": ok.ai_share.quantile(0.25),
            "p75_share": ok.ai_share.quantile(0.75),
            "mean_share": ok.ai_share.mean(),
            # pooled: sum of AI results / sum of results across keyword searches (searches overlap, so this
            # is search-weighted, not a library share)
            "pooled_share": ok.ai_count.sum() / ok.total.sum() if ok.total.sum() else None,
        })
    return df.groupby(by).apply(agg, include_groups=False).reset_index()


# ---------------------------------------------------------------- checks
def parse_report(counts: pd.DataFrame) -> pd.DataFrame:
    g = counts.groupby("site")
    return pd.DataFrame({
        "count_pages": g.size(),
        "parsed": g.total.apply(lambda s: s.notna().sum()),
        "parse_errors": g.parse_error.apply(lambda s: s.notna().sum()),
    }).assign(parse_rate=lambda d: d.parsed / d.count_pages).reset_index()


def zero_missing(sh: pd.DataFrame) -> pd.DataFrame:
    z = sh[(sh.total.isna()) | (sh.total == 0) | (sh.filtered_total.isna())].copy()
    z["issue"] = z.apply(lambda r: "missing total" if pd.isna(r.total) else
                         ("zero results" if r.total == 0 else "missing filtered total"), axis=1)
    return z[["site", "keyword", "category", "content", "total", "filtered_total", "issue"]]


def reliability(sh: pd.DataFrame, top: pd.DataFrame, counts: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for site, g in sh.groupby("site"):
        ok = g.dropna(subset=["total", "filtered_total"])
        ok = ok[ok.total > 0]
        rows.append({
            "site": site,
            "pairs_checked": len(ok),
            "filtered_gt_total": int((ok.filtered_total > ok.total).sum()),
            "filter_no_change (filtered == total)": int((ok.filtered_total == ok.total).sum()),
            "share_exactly_0": int((ok.ai_share == 0).sum()),
            "share_exactly_1": int((ok.ai_share == 1).sum()),
        })
    rel = pd.DataFrame(rows)
    return rel


def exclude_page_leak(con, phase: str) -> pd.DataFrame:
    """Adobe/Freepik: flagged-AI cards that still appear on an exclude-AI page (should be 0)."""
    from .proxy import read_raw
    from .sites import load_site
    out = []
    for site in ("adobe", "freepik"):
        s = load_site(site)
        rows = con.execute(
            "SELECT raw_path FROM raw_pages WHERE phase=? AND site=? AND kind='count' AND variant LIKE 'exclude__%' "
            "AND status=200 AND COALESCE(valid,1)=1", (phase, site)).fetchall()
        n_pages = n_cards = n_flag = 0
        for (p,) in rows:
            cards = s.parse_cards(read_raw(p))
            n_pages += 1
            n_cards += len(cards)
            n_flag += sum(1 for _, f in cards if f)
        out.append({"site": site, "exclude_pages": n_pages, "cards_on_exclude_pages": n_cards,
                    "flagged_ai_cards_on_exclude_pages": n_flag})
    return pd.DataFrame(out)


def visible(top: pd.DataFrame, sh: pd.DataFrame, subset: set[str]) -> pd.DataFrame:
    """Top-100 flagged share per keyword vs portfolio share on the same (all-content) search."""
    t = top[top.ai_flag.notna()]
    v = t.groupby(["site", "keyword"]).agg(positions=("position", "max"), flagged=("ai_flag", "sum")).reset_index()
    v["visible_share"] = v.flagged / v.positions
    p = sh[sh.content == "any"][["site", "keyword", "category", "ai_share"]].rename(columns={"ai_share": "portfolio_share"})
    v = v.merge(p, on=["site", "keyword"], how="left")
    v["subset"] = v.keyword.isin(subset)
    return v


# ---------------------------------------------------------------- charts
def _style(ax):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=INK2, length=0)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _finish(fig, title, subtitle, source, path):
    fig.text(0.02, 0.975, title, ha="left", va="top", fontsize=14, fontweight="bold", color=INK)
    fig.text(0.02, 0.975 - 0.33 / fig.get_figheight(), subtitle, ha="left", va="top", fontsize=10, color=INK2)
    fig.text(0.02, 0.012, source, ha="left", va="bottom", fontsize=7.5, color=INK2)
    fig.savefig(path, dpi=160, facecolor="white")
    plt.close(fig)


def chart_headline(site_sum: pd.DataFrame, path):
    d = site_sum[site_sum.content == "photo"].set_index("site").reindex(
        [s for s in SITE_ORDER if s in set(site_sum.site)]).dropna(subset=["median_share"]).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 4.6))
    fig.subplots_adjust(left=0.27, right=0.95, top=0.80, bottom=0.2)
    y = range(len(d))
    ax.barh(list(y), d.median_share, color=[COLOR[s] for s in d.index], height=0.55)
    ax.errorbar(d.median_share, list(y), xerr=[d.median_share - d.p25_share, d.p75_share - d.median_share],
                fmt="none", ecolor=INK2, elinewidth=1, capsize=3)
    for i, (s, r) in enumerate(d.iterrows()):
        ax.text(r.p75_share + 0.01, i, f"{r.median_share:.0%}", va="center", fontsize=10, color=INK)
    ax.set_yticks(list(y), [SITE_LABEL[s] for s in d.index], color=INK)
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
    _style(ax)
    _finish(fig, "Share of search results flagged as AI, photos only (lower bound)",
            f"Median across our {int(d.keywords.max())} commercial keywords (same for every site); whiskers = middle 50% of keywords",
            _source("*Dreamstime = AI-only filter / total. Vecteezy = free photos only."), path)


def chart_category(cat: pd.DataFrame, path):
    d = cat[cat.content == "photo"]
    sites = [s for s in SITE_ORDER if s in set(d.site)]
    cats = (d[d.site == "adobe"].sort_values("median_share").category.tolist()
            or sorted(d.category.unique()))
    fig, ax = plt.subplots(figsize=(10, 7))
    fig.subplots_adjust(left=0.2, right=0.95, top=0.86, bottom=0.14)
    h = 0.8 / len(sites)
    for i, s in enumerate(sites):
        ds = d[d.site == s].set_index("category").reindex(cats)
        ax.barh([c - (i - (len(sites) - 1) / 2) * h for c in range(len(cats))], ds.median_share,
                height=h * 0.85, color=COLOR[s], label=SITE_LABEL[s])
    ax.set_yticks(range(len(cats)), cats, color=INK)
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
    ax.legend(loc="lower right", frameon=False, fontsize=9)
    _style(ax)
    _finish(fig, "Flagged-as-AI share by category, photos only (lower bound)",
            "Median across our 200 commercial keywords (20 per category, same for every site)",
            _source("*Dreamstime = AI-only filter / total. Vecteezy = free photos only."), path)


def chart_visible(vis: pd.DataFrame, path):
    d = vis[vis.subset].dropna(subset=["portfolio_share"])
    sites = [s for s in SITE_ORDER if s in set(d.site)]
    fig, ax = plt.subplots(figsize=(10, 4.6))
    fig.subplots_adjust(left=0.30, right=0.95, top=0.80, bottom=0.2)
    rows = []
    for s in sites:
        g = d[d.site == s]
        rows += [(f"{SITE_LABEL[s]}", "Whole result set", g.portfolio_share.median(), COLOR[s], 1.0),
                 (f"{SITE_LABEL[s]}", "Top 100 shown", g.visible_share.median(), COLOR[s], 0.45)]
    for i, (lab, kind, v, c, a) in enumerate(rows[::-1]):
        ax.barh(i, v, color=c, alpha=a, height=0.6)
        ax.text(v + 0.01, i, f"{v:.0%}", va="center", fontsize=10, color=INK)
    ax.set_yticks(range(len(rows)), [f"{l} – {k}" for l, k, *_ in rows[::-1]], color=INK, fontsize=9)
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
    _style(ax)
    _finish(fig, "Flagged-as-AI share: whole result set vs the first 100 results (lower bound)",
            "Median across our 200 commercial keywords, all content types, default sort",
            _source("Top 100 = default sort, page order, per-card AI flag. Dreamstime and Vecteezy (free photos only) expose no per-card flag."),
            path)


def chart_large(large: pd.DataFrame, path):
    d = large[large.content == "photo"]
    sites = [s for s in ("adobe", "dreamstime") if s in set(d.site)]
    cats = d[d.site == "adobe"].sort_values("median_share").category.tolist()
    fig, ax = plt.subplots(figsize=(10, 6.5))
    fig.subplots_adjust(left=0.2, right=0.95, top=0.86, bottom=0.14)
    h = 0.38
    for i, s in enumerate(sites):
        ds = d[d.site == s].set_index("category").reindex(cats)
        ax.barh([c - (i - 0.5) * h for c in range(len(cats))], ds.median_share, height=h * 0.9,
                color=COLOR[s], label=SITE_LABEL[s])
    ax.set_yticks(range(len(cats)), cats, color=INK)
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
    ax.legend(loc="lower right", frameon=False, fontsize=9)
    _style(ax)
    _finish(fig, "Adobe Stock and Dreamstime on 1,000 keywords, photos only (lower bound)",
            "Median across our 1,000 commercial keywords, by category (100 each)",
            _source("*Dreamstime = AI-only filter / total."), path)


def chart_kneschke(adobe_lib: dict | None, adobe_med: float, path):
    rows = [("Kneschke, 8 Apr 2025\n(whole library)", KNESCHKE["share"], "#9c9c9c")]
    if adobe_lib:
        if "share_image" in adobe_lib:
            rows.append((f"This study, {IMAGES_FETCH_DATE}\n(whole library, images only)", adobe_lib["share_image"], COLOR["adobe"]))
        rows.append((f"This study, {_today()}\n(whole library, all types)", adobe_lib["share_any"], COLOR["adobe"]))
    rows.append((f"This study, {_today()}\n(median across our\n1,000 commercial keywords)", adobe_med, COLOR["adobe"]))
    fig, ax = plt.subplots(figsize=(9, 4.2))
    fig.subplots_adjust(left=0.36, right=0.95, top=0.76, bottom=0.22)
    for i, (lab, v, c) in enumerate(rows[::-1]):
        ax.barh(i, v, color=c, height=0.55)
        ax.text(v + 0.01, i, f"{v:.2%}" if v == KNESCHKE["share"] else f"{v:.1%}", va="center", fontsize=10, color=INK)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows[::-1]], color=INK, fontsize=9)
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
    _style(ax)
    _finish(fig, "Adobe Stock: share flagged as AI vs Robert Kneschke's April 2025 figure",
            "Baseline: Robert Kneschke's tracking (reported by PetaPixel): 47.85% AI on 8 April 2025",
            _source("Our figures: filters[gentech]=all vs =exclude, set explicitly, empty-keyword search. Images only = photos, illustrations, vectors (839M results;\nKneschke's total was 655M, scope unconfirmed). Shows a similar level, not a trend.", date="11–12 Dec 2026"), path)


# ---------------------------------------------------------------- main
def library_shares(con) -> pd.DataFrame:
    c = pd.read_sql_query("SELECT site, variant, content, total FROM counts WHERE phase='library'", con)
    if c.empty:
        return c
    a = c[c.variant == "all"].merge(c[c.variant != "all"], on=["site", "content"], suffixes=("", "_f"))
    a["ai_share"] = a.apply(lambda r: (r.total - r.total_f) / r.total if r.variant_f == "exclude"
                            else r.total_f / r.total, axis=1)
    a = a.rename(columns={"variant_f": "filter_variant", "total_f": "filtered_total"})[
        ["site", "content", "total", "filter_variant", "filtered_total", "ai_share"]]
    img = adobe_images_library(con)
    return pd.concat([a, pd.DataFrame([img])], ignore_index=True) if img else a


def adobe_images_library(con) -> dict | None:
    """Adobe whole-library, images only (photo+illustration+zip_vector=1, video/template/3d=0), gentech
    all vs exclude. Fetched as probe pages lib_pv_all / lib_pv_excl on 12 Dec 2026 (see report)."""
    from .proxy import read_raw
    rx = re.compile(r'"search_pagination":\{"total_results":(\d+)')
    got = {}
    for r in con.execute("SELECT variant, raw_path FROM raw_pages WHERE phase='probe' AND site='adobe' "
                         "AND variant IN ('lib_pv_all','lib_pv_excl') AND status=200 ORDER BY id"):
        m = rx.search(read_raw(r[1]))
        if m:
            got[r[0]] = int(m.group(1))
    if len(got) < 2:
        return None
    t, f = got["lib_pv_all"], got["lib_pv_excl"]
    return {"site": "adobe", "content": "image", "total": float(t), "filter_variant": "exclude",
            "filtered_total": float(f), "ai_share": (t - f) / t}


def run_analysis(phase: str = "full") -> dict:
    RESULTS.mkdir(exist_ok=True)
    QA.mkdir(exist_ok=True)
    CHARTS.mkdir(exist_ok=True)
    con = db.connect()
    kw, counts, top = load(con, phase)
    subset = set(kw[kw.depth == 1].keyword)
    sh = shares(counts)
    sh["method"] = sh.site.map(METHOD)
    sh["subset"] = sh.keyword.isin(subset)
    sh.to_csv(RESULTS / "keyword_shares_all.csv", index=False)

    # cross-site: SAME 200-keyword subset
    sub = sh[sh.subset]
    site_sum = summarise(sub, ["site", "content"])
    site_sum["method"] = site_sum.site.map(METHOD)
    site_sum["label"] = site_sum.site.map(SITE_LABEL)
    site_sum.to_csv(RESULTS / "cross_site_200_by_site.csv", index=False)
    cat = summarise(sub, ["site", "content", "category"])
    cat.to_csv(RESULTS / "cross_site_200_by_category.csv", index=False)

    # larger sample: Adobe + Dreamstime on 1,000
    big = sh[sh.site.isin(["adobe", "dreamstime"])]
    large = summarise(big, ["site", "content"])
    large.to_csv(RESULTS / "adobe_dreamstime_1000_by_site.csv", index=False)
    large_cat = summarise(big, ["site", "content", "category"])
    large_cat.to_csv(RESULTS / "adobe_dreamstime_1000_by_category.csv", index=False)

    # top / bottom 10 keywords (photos, subset for all sites; 1,000 for Adobe/Dreamstime)
    tb = []
    for (site, scope), g in [((s, "200 subset"), sub[(sub.site == s) & (sub.content == "photo")]) for s in SITE_ORDER] + \
                            [((s, "1,000"), big[(big.site == s) & (big.content == "photo")]) for s in ("adobe", "dreamstime")]:
        g = g.dropna(subset=["ai_share"]).sort_values("ai_share")
        for rank, (_, r) in enumerate(g.tail(10).iloc[::-1].iterrows(), 1):
            tb.append({"site": site, "scope": scope, "end": "top", "rank": rank, "keyword": r.keyword,
                       "category": r.category, "ai_share": r.ai_share, "total": r.total})
        for rank, (_, r) in enumerate(g.head(10).iterrows(), 1):
            tb.append({"site": site, "scope": scope, "end": "bottom", "rank": rank, "keyword": r.keyword,
                       "category": r.category, "ai_share": r.ai_share, "total": r.total})
    pd.DataFrame(tb).to_csv(RESULTS / "top_bottom_keywords_photo.csv", index=False)

    # visible vs portfolio
    vis = visible(top, sh, subset)
    vis.to_csv(RESULTS / "visible_vs_portfolio.csv", index=False)
    vis_sum = vis.groupby(["site", "subset"]).agg(
        keywords=("keyword", "count"), median_positions=("positions", "median"),
        median_visible=("visible_share", "median"), mean_visible=("visible_share", "mean"),
        median_portfolio=("portfolio_share", "median")).reset_index()
    vis_sum.to_csv(RESULTS / "visible_vs_portfolio_summary.csv", index=False)

    # QA
    pr = parse_report(counts)
    pr.to_csv(RESULTS / "parse_rate_by_site.csv", index=False)
    zm = zero_missing(sh)
    zm.to_csv(RESULTS / "zero_or_missing_keywords.csv", index=False)
    rel = reliability(sh, top, counts).merge(exclude_page_leak(con, phase), on="site", how="left")
    rel.to_csv(RESULTS / "filter_reliability.csv", index=False)
    counts.sample(n=min(40, len(counts)), random_state=11)[
        ["site", "keyword", "variant", "content", "url", "total", "parse_error"]].rename(
        columns={"total": "parsed_value"}).to_csv(QA / "sample.csv", index=False)

    credits = pd.read_sql_query(
        "SELECT phase, site, option, COUNT(*) AS requests_stored, SUM(credits) AS credits FROM raw_pages "
        "GROUP BY phase, site, option ORDER BY phase, site", con)
    credits.to_csv(RESULTS / "credits_by_phase_site.csv", index=False)

    lib = library_shares(con)
    if not lib.empty:
        lib.to_csv(RESULTS / "library_wide_shares.csv", index=False)
    adobe_lib = None
    if not lib.empty and ((lib.site == "adobe") & (lib.content == "any")).any():
        r = lib[(lib.site == "adobe") & (lib.content == "any")].iloc[0]
        adobe_lib = {"share_any": r.ai_share, "total": r.total}
        im = lib[(lib.site == "adobe") & (lib.content == "image")]
        if not im.empty:
            adobe_lib.update(share_image=im.iloc[0].ai_share, total_image=im.iloc[0].total)

    # charts
    chart_headline(site_sum, CHARTS / "1_headline_photos_200.png")
    chart_category(cat, CHARTS / "2_category_photos_200.png")
    chart_visible(vis, CHARTS / "3_visible_vs_portfolio.png")
    chart_large(large_cat, CHARTS / "4_adobe_dreamstime_1000.png")
    a_med = large[(large.site == "adobe") & (large.content == "any")].median_share.iloc[0]
    chart_kneschke(adobe_lib, a_med, CHARTS / "5_adobe_vs_kneschke.png")

    pd.set_option("display.width", 200)
    print("\n== parse rate\n", pr.to_string(index=False))
    print("\n== cross-site, 200-keyword subset\n",
          site_sum[["site", "content", "keywords_with_share", "median_share", "p25_share", "p75_share", "pooled_share"]].to_string(index=False))
    print("\n== Adobe + Dreamstime, 1,000 keywords\n",
          large[["site", "content", "keywords_with_share", "median_share", "p25_share", "p75_share", "pooled_share"]].to_string(index=False))
    print("\n== visible vs portfolio\n", vis_sum.to_string(index=False))
    print("\n== filter reliability\n", rel.to_string(index=False))
    print(f"\n== zero/missing rows: {len(zm)}")
    if not lib.empty:
        print("\n== library-wide\n", lib.to_string(index=False))
    return {"site_sum": site_sum, "large": large, "vis_sum": vis_sum, "parse": pr, "lib": lib}
