# Synthetic Stock Index

How much of what stock sites return in search is **flagged as AI**?

We searched 1,000 commercial keywords on Adobe Stock and Dreamstime, and 200 of them on Freepik and Vecteezy. For each search we compared the result count with and without the site's own AI filter. The data comes from public search pages fetched on 11–12 December 2026 (US).

> Every number here is a **lower bound**. It counts only images the site itself flags as AI. Unflagged AI images are counted as non-AI.

## Key findings

- **Adobe Stock:** a median of **39%** of photo results are flagged as AI, across our 1,000 commercial keywords. Library-wide, it's 47.7% of images (photos, illustrations and vectors).
- **Freepik and Vecteezy (free photos only)** are higher, at about **half** of photo results (median across the same 200 keywords).
- **Most AI sits deeper in the results.** On Adobe, a median of 44% of a keyword's full result set is flagged as AI, but only 10% of its first 100 results (200 keywords, all content).
- **Searches for people and real places are the least affected.** Interiors, holidays and tech concepts are the most.

![Share of photo results flagged as AI](results/charts/1_headline_photos_200.png)

![First 100 results vs the full result set](results/charts/3_visible_vs_portfolio.png)

![By category](results/charts/2_category_photos_200.png)

### Compared with Robert Kneschke's figure

Robert Kneschke's tracking, reported by PetaPixel, put Adobe Stock at **47.85% AI on 8 April 2025**. Our images-only count is **47.7%**. That's a similar level, but the two counts may cover different content types, so it is not a trend.

![Adobe vs Kneschke](results/charts/5_adobe_vs_kneschke.png)

**Full report:** [`results/report.md`](results/report.md) covers method, data quality, limits and the claims the data does and does not support.

## Sites

| Site | Keywords | How the AI share is measured |
|---|---|---|
| Adobe Stock | 1,000 | (all − AI excluded) / all |
| Dreamstime\* | 1,000 | AI-only / all |
| Freepik | 200 | (all − AI excluded) / all |
| Vecteezy (free photos only) | 200 | (all − AI excluded) / all |

\*Dreamstime's exclude-AI setting can't be set in a URL, so it uses a different method and shouldn't be ranked against the others.

Shutterstock and 123RF were dropped, and Pixabay was not added, because none of them had a usable AI filter. The evidence is in [`docs/selectors.md`](docs/selectors.md).

## How it works

<img src="docs/screenshots/how-it-works.png" width="640" alt="Job list, async Python client, ScrapeOps proxy, stock site, validator, raw page and ledger, then analysis">

An ignored URL parameter doesn't raise an error, so every filter had to change the count on real pages before it was used. This is Vecteezy: the first parameter is ignored, the second works.

<img src="docs/screenshots/vecteezy-filter.png" width="720" alt="Vecteezy search: one URL parameter leaves the AI filter on All, the other switches it to Non-AI">

## What's in the repo

| Path | Contents |
|---|---|
| `results/` | Report, CSV tables and charts |
| `qa/sample.csv` | 40 random rows with their URLs, for checking by hand |
| `docs/selectors.md` | Which URLs, filters and selectors were tested, and how |
| `sites/` | One config file per site |
| `scripts/` | Small helpers: trace one request, print results, probe a URL |
| `ssi/`, `run.py` | The scraper and the analysis |
| `tests/` | Unit tests |

Raw HTML pages and the database stay local and are not published.

## Run it yourself

You need Python 3.12 and a [ScrapeOps](https://scrapeops.io) API key.

```bash
python -m venv .venv
source .venv/Scripts/activate      # macOS/Linux: source .venv/bin/activate   PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env               # then add your key to .env
python -m pytest -q
```

Then run the steps in order. Each one is resumable.

```bash
python run.py verify --max-cost 10      # test which fetch option works per site
python run.py keywords                  # build the 1,000-keyword list
python run.py pilot                     # small test run, then prints a credit estimate
python run.py full --approved --sites adobe dreamstime
python run.py full --approved --sites freepik vecteezy --depth-only --max-credits 13000
python run.py library                   # whole-library totals
python run.py analyse --phase full      # writes results/ and charts
```

The full run used about 19,800 ScrapeOps credits. Concurrency is capped at 50 in code.

### See it run

Setup, tests and finding the cheapest fetch option that works:

<img src="docs/screenshots/setup-and-discovery.png" width="720" alt="Terminal: install, 12 tests pass, keywords built, plain requests work for Adobe and Dreamstime">

A tiny run on three keywords, then `python scripts/show_results.py`:

<img src="docs/screenshots/mini-run.png" width="720" alt="Terminal: 24 requests, then a table of results with and without AI and the flagged share">

One request on the wire (`python scripts/trace_one.py`):

<img src="docs/screenshots/one-request-trace.png" width="720" alt="Terminal: DNS, TCP and TLS timings, then the wait, download size and parsed count">

These terminal images are drawn from real captured output.

## Rules

- Public pages only. No logins and no image downloads.
- A filter or selector counts as confirmed only after it has worked on real pages for 3 keywords.
- The API key is read from `.env` only, and is never printed or stored.

## License

MIT. See [LICENSE](LICENSE).
