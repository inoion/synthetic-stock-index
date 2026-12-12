# Selector and filter verification (Phase 1)

Checked 2026-12-11 with the ScrapeOps Proxy API (`country=us`). Test keywords: "business meeting", "healthy food", "christmas". Each was fetched in every filter state and saved gzipped under `data/raw/verify/` (probes under `data/raw/probe/`). All checks used grep and regex on the saved files.

**Status key:** *confirmed* means seen on real pages for all 3 keywords, and the value changes with the filter as expected. *unconfirmed* means not shown to work. *not working* means tested and the site ignores it.

## Result

| Site | Kept? | ScrapeOps option | Credits/request | Why |
|---|---|---|---|---|
| Adobe Stock | **yes** | plain | 1 | Count and AI flag parse in both filter states |
| Freepik | **yes** | `render_js=true` | 10 | Plain, premium L1 and L2 got an Akamai Bot Manager challenge (`bm-verify`, ~2.4 KB). Residential returned 500. |
| Dreamstime | **yes, method change** | plain | 1 | The exclude-AI URL parameter is ignored, so the **AI-only** filter is used: share = only ÷ all |
| Shutterstock | **dropped** | residential (only option that got through) | 10 | No working AI filter on search, and no per-asset AI field |
| 123RF | **dropped** | plain | 1 | The count is capped at 10,000 for every keyword, and there's no per-card AI field |

ScrapeOps escalation ladder, cheapest first: plain → premium L1 → premium L2 → residential → render_js. The DB table `site_options` logs every step.

## Field table

| Field | Site | Selector / param | Example URL | Status |
|---|---|---|---|---|
| AI filter: all | Adobe | `filters[gentech]=all` (set explicitly) | https://stock.adobe.com/search?k=healthy+food&filters%5Bgentech%5D=all | confirmed |
| AI filter: exclude | Adobe | `filters[gentech]=exclude` | https://stock.adobe.com/search?k=healthy+food&filters%5Bgentech%5D=exclude | confirmed (49.45M → 25.19M) |
| Photos only | Adobe | `filters[content_type:photo]=1` and every other content_type `=0` | see `raw_pages.url` | confirmed (49.45M → 35.41M) |
| Total count | Adobe | regex `"search_pagination":\{"total_results":(\d+)` (embedded JSON) | — | confirmed |
| Result cards + AI flag | Adobe | embedded JSON, one object per card: `"content_id":N … "is_gentech":true/false`. Order matches `data-content-id` order in the HTML. 100 per page. | — | confirmed (300/300 cards flagged) |
| Default state | Adobe | page JSON `"isGenTechExcludedByDefault":false` for our requests, but we set the filter explicitly anyway | — | observed |
| AI filter: all | Freepik | no `ai` param. The page echoes `initialActiveFilters` with no AI filter. | https://www.freepik.com/search?format=search&query=healthy+food | confirmed |
| AI filter: exclude | Freepik | `ai=excluded`. Echoed as `["aiGenerated","excluded"]`. | https://www.freepik.com/search?format=search&query=healthy+food&ai=excluded | confirmed (6.98M → 4.44M) |
| Photos only | Freepik | `type=photo`. Echoed as `["type","photo"]`. | …&type=photo | confirmed |
| Total count | Freepik | regex `"pagination":\{"total":(\d+)` | — | confirmed |
| Result cards + AI flag | Freepik | embedded JSON `{"hasPrompt":…,"isAIGenerated":true/false,…,"id":N}`. 50 per page; page 2 via `page=2` (1 of 50 ids repeated page 1 because ranking shifts, so ids are de-duplicated). | — | confirmed. Exclude pages show 0 flagged items. |
| Branding | Freepik | page config names `www.magnific.com` as the domain (Freepik → Magnific rebrand). The URL used is freepik.com. | — | observed |
| AI filter: exclude | Dreamstime | `s_exc_ai=1` / `y` in the URL is **ignored**. The server echoes `s_exc_ai:"0"` and the count doesn't change. Exclude is a session option set by POST to `ajax/memoptions.php`. | …&s_exc_ai=1 | **not working** |
| AI filter: only | Dreamstime | `s_onlyai=y`. Echoed in `varSHget` as `s_onlyai:"y"`. | https://www.dreamstime.com/search.php?srh_field=healthy+food&s_onlyai=y | confirmed (18.77M → 5.03M) |
| Photos only | Dreamstime | `s_ph=y&s_il=n&s_video=n&s_audio=n`. Echoed. | …&s_ph=y&s_il=n&s_video=n&s_audio=n | confirmed (18.77M → 13.49M) |
| Total count | Dreamstime | regex `<title>\s*([\d,]+)\s` ("18,771,484 Healthy Food Stock Photos …") | — | confirmed |
| Card AI flag | Dreamstime | no structured badge. "AI generated" only shows up in contributor titles. | — | unconfirmed, so not used |
| AI filter | Shutterstock | `image_type=ai_generated` (a UI string exists) is **ignored**: same total ±10 and the same first asset ids as no filter | https://www.shutterstock.com/search/healthy-food?image_type=ai_generated | **not working** |
| Total count | Shutterstock | `"pagination":{… "totalRecords":N}` in `__NEXT_DATA__` | — | confirmed (but site dropped) |
| Card AI flag | Shutterstock | asset keys: alt, aspect, channels, contentTier, … No AI field. | — | not present |
| Bot wall | Shutterstock | plain / premium get a 200 "Try our API" page (`errorDetails: 'Blocked'`, 2.9 KB) that ScrapeOps **bills** | — | observed |
| Total count | 123RF | `searchResults.meta.total` = **10000** for all 3 keywords (`max_page` 100), which is a display cap | https://www.123rf.com/stock-photo/healthy_food.html | **not usable** |
| Card AI flag | 123RF | card attributes: cd_code, contributor_name, description, … No AI field. | — | not present |
| Bot wall | 123RF | `render_js` gets an AWS WAF "Let's confirm you are human" page | — | observed |

## Notes that affect the analysis

- **Every share is a lower bound.** Filters only catch what the site has flagged as AI (Adobe: contributor label plus Adobe's own detection). Users report AI images getting past the exclude filters.
- **Dreamstime uses a different method** (AI-only count ÷ total, not total minus excluded). If its AI-only filter is narrower than an exclude filter would be, the Dreamstime share is lower still. Compare Dreamstime with the others carefully.
- **Adobe "all content"** is Adobe's default mix (images plus video, templates and 3D; audio off). The photos-only cut is the cleanest comparison across sites.
- Page 2 rankings can shift a little between requests, so Freepik positions 51–100 are approximate.
- ScrapeOps bills some 200-status bot walls (Shutterstock). The pipeline validates every page, keeps billed walls in the ledger, and retries them.

## Replacement candidates (checked 2026-12-11, 10-credit cap per site, plain only)

A site is added only when the count and the AI filter are both *confirmed* on all 3 test keywords. Vecteezy passed. Pixabay did not.

Vecteezy pilot: 20 keywords, 40/40 counts parsed, 40 credits. It then ran on the 200-keyword subset: 400/400 parsed. Its share is reported as **free photos only**. The empty-keyword (whole-library) page `/free-photos/` has no count, so Vecteezy has no library-wide figure.

### Vecteezy: ADDED 2026-12-11, free photos only (12 credits used for the checks)

| Field | Finding | Status |
|---|---|---|
| Access | plain works (200, ~1.4 MB real page, no bot wall) | confirmed |
| Total count | `data-search-results-count="N"` (also `Browse N …` in meta). business meeting 2,619 · healthy food 7,749 · christmas 5,562 | **confirmed** (3/3) |
| Scope | `/search?qterm=…` redirects to `/free-photos/<slug>`, and `data-search-total-pro-results="0"`. The count covers **free photos only**, not the full library | confirmed (limit) |
| AI filter: `?is_ai_generated=not_ai_generated` | Ignored. The same count and first ids, and the page shows `is_ai_generated_all` as checked. The `/search` redirect also drops the params | not working |
| AI filter: `/free-photos/<slug>?is_ai_generated-not_ai_generated=true` (the `data-filter-param` form) | business meeting 2,619 → 1,162; healthy food 7,749 → 4,492; christmas 5,562 → 3,005. Every filtered page shows `is_ai_generated_not_ai_generated` as checked, the first ids change, and 0 of 100 card slugs contain "ai-generat" (9–14 do unfiltered) | **confirmed** (3/3) |
| Per-card AI flag | None. Cards carry `data-item-id`, `data-content-type`, `data-pro`. "ai-generated" shows up only in some uploader-written titles or slugs, which is not a flag | not available |

### Pixabay: not added, no AI filter found (6/10 credits used)

| Field | Finding | Status |
|---|---|---|
| Access | plain works (200, ~1 MB real page) | confirmed |
| Total count | `<h1>21,390 Free images of Business Meeting</h1>` (the `<title>` rounds to "20,000+"). Only checked on business meeting | unconfirmed (1/3) |
| AI filter | The filter panel ("Content type", "Orientation" …) is built client-side, and no filter params appear in the server HTML. The locale and bootstrap JSON returned 404; the client and chunk JS are loader stubs with no filter names. No parameter found to test | **unconfirmed / not found** |
| Per-card AI flag | None structured. AI images appear as `/illustrations/ai-generated-…` URLs and "Ai Generated" tags in JSON-LD, which are uploader tags, not a flag | not available |
