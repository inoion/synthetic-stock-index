# Synthetic Stock Index: how much stock imagery is flagged as AI?

*Data fetched 11 December 2026 from public US search pages (the Adobe images-only library count on 12 December). Every share below is a **lower bound**: it counts only assets that the site itself flags as AI. Unflagged AI images are counted as non-AI.*

## Headline findings

All headline numbers use the photos-only cut and are the **median across our 200 commercial keywords**, the same keywords on every site. Keywords are not weighted by real search volume, so these are medians over our keyword list, not shares of real buyer searches.

1. **Adobe Stock: a median of 39% of photo search results are flagged as AI** across our 200 commercial keywords (middle 50% of keywords: 29%–48%).
   - The median across our 1,000 commercial keywords is 39.4%.
   - The whole library, from an empty-keyword search, is 41.7% for photos, 47.7% for images (photos, illustrations and vectors) and 46.0% for all asset types: 416.6M of 905.1M results.
2. **Freepik (50%) and Vecteezy free photos only (48%) have higher medians than Adobe** across the same 200 commercial keywords.
   - Dreamstime's AI-only filter returns 9%. That figure is measured differently and is not comparable one-for-one (see Method).
3. **The first 100 results are much less AI-flagged than the full result set.** On Adobe the first 100 results are a median 10% flagged as AI, against 44% for the full result set (all content types, median across our 200 commercial keywords). Freepik: 8% vs 42%.
   - The first 100 results held a smaller AI share than the full result set for 195 of 200 Adobe keywords and for all 200 Freepik keywords.

### Adobe Stock vs Robert Kneschke's tracking

Robert Kneschke's tracking, reported by PetaPixel, put Adobe Stock at **47.85% AI on 8 April 2025**: about 313M AI vs 342M other assets. Credit for that series is his.

Our explicit-filter counts on 11 and 12 December 2026, from an empty-keyword search:

| Scope | All results | AI excluded | Flagged as AI |
|---|---|---|---|
| Images only (photos, illustrations, vectors) | 839,319,908 | 439,236,796 | **47.7%** (400.1M) |
| All asset types (adds video, templates, 3D) | 905,054,955 | 488,432,639 | 46.0% |
| Photos only | 450,713,388 | 262,594,798 | 41.7% |

- **Images only:** `filters[content_type:photo|illustration|zip_vector]=1`, with video, template and 3D set to 0. The page echoes those settings, and the cards are only JPEG, Illustrator and SVG files. Adobe's separate `content_type:image=1` switch is not an images-only filter: the page turns every content type on and returns the all-types total (905.2M), so we did not use it.
- **Scope vs Kneschke:** his April 2025 figure is described as AI vs other assets, about 655M in total. Images only is the closest match to that, but we couldn't confirm which content types his count included. The library has also grown: 839M images now vs 655M then.
- **Fair to say:** Adobe Stock's images are flagged as AI at a similar level to the share Kneschke reported in April 2025 (47.7% vs 47.85%).
- **Not supported:** any trend, up or down. These are two snapshots that may differ in scope, so they show a similar level, nothing more.

![Adobe vs Kneschke](charts/5_adobe_vs_kneschke.png)

## Results

### Cross-site comparison: the same 200 keywords on every site

| Site | Method | Photos-only median (IQR) | All-content median | Keywords parsed |
|---|---|---|---|---|
| Freepik | (all − `ai=excluded`) / all | **49.5%** (41.3–56.1) | 42.2% | 200 / 200 |
| Vecteezy (free photos only) | (all − `not_ai_generated`) / all | **47.6%** (42.7–55.0) | n/a | 200 / 200 |
| Adobe Stock | (all − `gentech=exclude`) / all | **38.8%** (29.4–48.3) | 44.0% | 200 / 200 |
| Dreamstime* | AI-only / all | **9.2%** (5.6–13.9) | 25.6% | 200 / 200 |

\*Dreamstime's exclude-AI setting can't be set by URL, so we use its AI-only filter. It is labelled separately because it may count a different set of assets.

![Headline](charts/1_headline_photos_200.png)

**By category (photos, median keyword share, 200-keyword subset):**

| Category | Adobe | Freepik | Vecteezy (free photos only) | Dreamstime* |
|---|---|---|---|---|
| lifestyle | 51.7% | 50.0% | 53.9% | 17.8% |
| holidays | 50.4% | 61.9% | 53.3% | 15.3% |
| food | 43.7% | 44.3% | 50.1% | 9.6% |
| nature | 39.8% | 53.1% | 41.1% | 10.6% |
| technology | 39.6% | 54.6% | 47.9% | 17.1% |
| education | 37.4% | 52.2% | 49.0% | 7.6% |
| health | 33.8% | 40.5% | 46.6% | 6.2% |
| travel | 33.1% | 47.2% | 39.9% | 7.1% |
| business | 31.3% | 44.9% | 54.6% | 6.3% |
| people | 24.0% | 40.9% | 50.8% | 1.2% |

![Category](charts/2_category_photos_200.png)

- **Pattern:** keywords about people and real places are least flagged; interiors, holidays and abstract tech themes are most flagged. On Adobe and Dreamstime, people is the lowest category.
- **Vecteezy is the exception:** its free-photo pool is AI-heavy even for people (50.8%).

**Most and least flagged photo keywords (200-keyword subset):**

| Site | Top 10 | Bottom 10 |
|---|---|---|
| Adobe | minimalist interior 91%, artificial intelligence 90%, jack o lantern 77%, cozy home 75%, presentation 75%, server room 72%, home decor 71%, plants indoor 70%, trick or treat 70%, data center 67% | video call 14%, passport 14%, young man 14%, mother and child 17%, happy people 18%, island 18%, teenager 19%, weekend 20%, young woman 20%, coworking space 20% |
| Freepik | artificial intelligence 80%, minimalist interior 80%, fireworks 79%, plants indoor 79%, trick or treat 78%, snowman 77%, halloween 75%, lightning 75%, robot 75%, cozy home 71% | relaxing at home 24%, video call 25%, young woman 26%, weekend 26%, young man 26%, teenager 27%, happy people 28%, weight loss 28%, smartphone 31%, passport 31% |
| Vecteezy (free photos only) | server room 82%, graduation cap 77%, artificial intelligence 71%, champagne toast 68%, senior couple 67%, diploma 67%, minimalist interior 66%, burger 65%, jack o lantern 65%, data center 65% | video call 30%, password 34%, nature 34%, gardening 34%, clouds 34%, trees 34%, sky 34%, summer 35%, garden 35%, travel 35% |
| Dreamstime* | minimalist interior 75%, artificial intelligence 62%, plants indoor 48%, home decor 44%, cozy home 42%, server room 41%, jack o lantern 37%, data center 37%, presentation 35%, lightning 31% | smiling woman, teenager, smiling man, young woman, young man, happy people, elderly woman, video call, mother and child, senior couple (all 0–1%) |

The full list, including the 1,000-keyword top and bottom for Adobe and Dreamstime, is in `top_bottom_keywords_photo.csv`.

**Required keywords (photos-only share):**

| Keyword | Adobe | Freepik | Vecteezy (free photos only) | Dreamstime* |
|---|---|---|---|---|
| business meeting | 32.0% | 46.9% | 55.6% | 5.1% |
| healthy food | 43.6% | 36.5% | 42.0% | 9.7% |
| family dinner | 56.6% | 67.6% | 57.9% | 20.7% |
| christmas | 48.8% | 54.5% | 46.0% | 14.7% |
| remote work | 31.2% | 51.2% | 55.4% | 11.2% |

### Larger sample: Adobe Stock and Dreamstime on all 1,000 keywords

This table is separate from the cross-site comparison because Freepik and Vecteezy (free photos only) ran on the 200-keyword subset only.

| Site | Content | Median (IQR) | Keywords |
|---|---|---|---|
| Adobe Stock | photos | **39.4%** (27.4–49.8) | 1,000 |
| Adobe Stock | all content | 42.7% (31.8–51.7) | 1,000 |
| Dreamstime* | photos | **9.2%** (4.9–16.1) | 994 |
| Dreamstime* | all content | 24.9% (14.5–35.3) | 999 |

By category (photos): Adobe ranges from 23.0% (travel) to 53.5% (holidays). Dreamstime ranges from 3.1% (people) to 17.2% (holidays). The 200-keyword subset gives almost the same medians as the full 1,000 (Adobe photos 38.8% vs 39.4%), so the subset is representative for these two sites.

- **Most flagged on Adobe (1,000):** minimalist interior 91%, artificial intelligence 90%, minimalism 88%, meal prep 88%, sustainable living 84%.
- **Least flagged on Adobe (1,000):** netflix 2%, lego 4%, barcelona 5%, english lesson 5%, spain 6%. These are brands and real places, where editorial and real photos dominate.

![Adobe and Dreamstime, 1,000 keywords](charts/4_adobe_dreamstime_1000.png)

### Whole-library totals (empty-keyword search)

| Site | Content | Total results | AI share |
|---|---|---|---|
| Adobe Stock | all | 905,054,955 | 46.0% |
| Adobe Stock | images (photos, illustrations, vectors) | 839,319,908 | 47.7% |
| Adobe Stock | photos | 450,713,388 | 41.7% |
| Freepik | all | 130,965,233 | 42.1% |
| Freepik | photos | 91,659,334 | 51.5% |
| Dreamstime* | all | 306,679,932 | 28.4% (AI-only / all) |
| Dreamstime* | photos | 175,477,223 | 10.4% (AI-only / all) |
| Vecteezy (free photos only) | free photos | not available (the empty search page has no count) | |

### The first 100 results vs the whole result set

| Site | Keywords | Median top-100 share | Pooled top-100 share | Median whole-result share |
|---|---|---|---|---|
| Adobe (200 subset) | 200 | **10.1%** | 14.2% | 44.0% |
| Adobe (all 1,000) | 1,000 | 14.0% | 17.7% | 42.7% |
| Freepik (200 subset) | 200 | **8.5%** | 11.1% | 42.2% |

The top 100 is the default sort as served to a logged-out US visitor, in page order, using each card's own AI flag: Adobe `is_gentech`, Freepik `isAIGenerated`. Dreamstime and Vecteezy (free photos only) show no per-card flag, so they have no visible-share figure.

![Visible vs whole](charts/3_visible_vs_portfolio.png)

## Method

1. **Sites:**
   - *Kept:* Adobe Stock, Freepik, Dreamstime, Vecteezy free photos only (added as a replacement).
   - *Dropped:* Shutterstock, because its AI filter parameter is ignored and its results carry no AI field. 123RF, because its count is capped at 10,000 and there's no AI field.
   - *Not added:* Pixabay, because no AI filter was found.
   - Evidence for each decision is in `docs/selectors.md`.
2. **Keywords:** 1,000 commercial keywords in 10 categories (100 each). A fixed subset of 200 (the first 20 per category) is used for every cross-site comparison and for the top-100 measure.
3. **Counts:** for each keyword the total result count was read twice, once with the AI filter off and once with it set, both as all content and as photos only. Adobe's `filters[gentech]` was set explicitly in both states (`=all` and `=exclude`), and the exact URL of every request is stored.
4. **Share per keyword:**
   - (total − total excluding AI) / total for Adobe, Freepik and Vecteezy (free photos only);
   - AI-only / total for Dreamstime.
   - Site figures are the median across keywords. The pooled share (sum of AI results / sum of results) is also in the CSVs. Searches overlap, so pooled is weighted by search, not by library.
5. **Fetching:** ScrapeOps Proxy API, US, cheapest option that worked:
   - *plain:* Adobe, Dreamstime, Vecteezy (free photos only)
   - *render_js:* Freepik, which serves a bot check to cheaper options
   - At most 46–50 concurrent requests. Every billed page is stored gzipped in `data/raw/`.
6. **Validation:** a page is accepted only if it is a real search page and its count parses. Bot-check pages were rejected and retried.

## Data quality

- **Parse rate:** 9,193 of 9,200 count pages parsed (99.92%).
  - Adobe 4,000/4,000; Freepik 800/800; Vecteezy (free photos only) 400/400.
  - Dreamstime 3,993/4,000. The 7 failures are AI-only pages whose title carries no count although results are listed: youtuber, selfie stick, zoom class, yearbook, netflix and parent teacher meeting (×2). They are recorded as missing, not zero. List in `zero_or_missing_keywords.csv`.
- **Zero results:** no keyword returned zero results on any site.
- **Filter sanity:** in 4,593 checked keyword pairs, the filtered count was never larger than the unfiltered count, the filter always changed the count, and no share was exactly 0 or 1.
- **Exclude pages:** on Adobe, 0 of 199,928 cards on exclude-AI pages carried the AI flag. On Freepik, **19 of 19,973 (0.1%)** did, so Freepik's exclude filter leaks slightly. That leak is about 0.1% of the cards shown.
- **Adobe card flag vs filter (consistency check, 5 credits):**
  - We fetched `filters[gentech]=only` for business meeting, healthy food, christmas, happy people and travel. The page shows the filter as `only`, and **500 of 500 cards (100%) carry `is_gentech=true`**.
  - On the 2,000 exclude-AI pages of the full run, 0 of 199,928 cards (0%) carry it. The card flag and the filter agree, so the top-100 share and the filter-based share measure the same thing.
  - AI-only count + exclude count matched the total to within 0.002% for 3 keywords. Happy people (−1.6%) and travel (−0.3%) are off by more, likely drift between fetches several hours apart.
- **QA sample:** `qa/sample.csv` has 40 random rows (URL plus parsed value) for checking by hand.
- **Browser spot-check:** 12 pages from `qa/sample.csv` were opened in a normal browser. Claude in Chrome checked 6, and the author checked 6 by hand on 11 Dec 2026. All 12 match the stored count, allowing for Freepik's rounding.

  | Site | Keyword | Variant | Stored | Browser | Checked by |
  |---|---|---|---|---|---|
  | Adobe | business card | all, any | 8,140,859 | 8,140,865 | Claude in Chrome |
  | Adobe | elderly man | all, photo | 1,876,935 | 1,876,935 | Claude in Chrome |
  | Adobe | blood pressure | all, any | 249,608 | 249,608 | author |
  | Adobe | laboratory | exclude, any | 3,419,497 | 3,419,497 | author |
  | Dreamstime | big data | all, photo | 159,380 | 159,380 | Claude in Chrome |
  | Dreamstime | pilates | AI-only, any | 16,143 | 16,143 | Claude in Chrome |
  | Dreamstime | learning letters | AI-only, photo | 4,042 | 4,042 | author |
  | Freepik | hospital | exclude, photo | 632,756 | 632.4k | author |
  | Freepik | swimming pool | exclude, any | 186,330 | 185.7k (−0.3%) | author |
  | Freepik | portrait | all, photo | 10,665,477 | 10.66m | author |
  | Vecteezy (free photos only) | pencil | all | 2,850 | 2,850 | Claude in Chrome |
  | Vecteezy (free photos only) | programmer | all | 780 | 780 | Claude in Chrome |

  Freepik shows rounded counts in the browser (for example "632.4k"), so its check matches to the rounding, not to the exact number. The small gaps (Adobe business card +6, Freepik swimming pool −0.3%) are consistent with the library changing between the fetch and the check.

### Where the filter or label looks less reliable

- **Dreamstime:** the AI-only method gives much lower shares than the other sites, especially for photos (9%). Either Dreamstime labels much less AI, or its AI-only filter is narrower than the other sites' exclude filters. We can't tell which, so it is reported separately and should not be ranked against the others.
- **Vecteezy:** covers free photos only. The paid library may differ.
- **Every site:** the share depends on uploaders or the site declaring AI. Unlabelled AI images are invisible to this method, which is why all figures are lower bounds.

## Limits: what the data can and cannot support

**It can support:**
- the share of search results each site **flags** as AI on 11 December 2026, for US visitors, per keyword and category;
- the gap between what a library holds and what its first 100 results show;
- an Adobe library-wide share comparable in level to Kneschke's figure.

**It cannot support:**
- the true amount of AI imagery, since unlabelled AI is missed;
- trends over time, since this is one snapshot and the library scope may differ from Kneschke's;
- claims about sales or downloads;
- personalised or logged-in rankings;
- non-US results;
- Vecteezy's paid library;
- a strict Dreamstime-vs-others ranking.

The top-100 order may also shift between page requests. Repeats were removed, which lost on average 0.1 positions per keyword on Adobe and 1.1 on Freepik.

## Publishing notes

- Publish the counts, CSVs and charts in `results/`, not the raw HTML in `data/raw/`. The raw pages stay local as the audit trail, and `.gitignore` excludes them.
- Keep the "free photos only" label on every Vecteezy figure, and the AI-only / total label on Dreamstime.
- Describe figures as the "median across our 1,000 (or 200) commercial keywords". The keywords are not weighted by search volume.

## Credits

**19,773 ScrapeOps credits** for the study, plus 4 for the Adobe images-only library count added afterwards (19,777 in the ledger):

| Stage | Credits |
|---|---|
| Phase 1 checks and probes | 249 |
| Pilot | 1,050 |
| Full run: Adobe (4,000) and Dreamstime (4,015) | 8,015 |
| Full run: Freepik 200-keyword subset (10,000) and Vecteezy free photos only (400) | 10,400 |
| Whole-library totals | 54 |
| Adobe card-flag check (`gentech=only`, 5 keywords) | 5 |
| **Total** | **19,773** |
| Adobe whole-library, images only (added 12 Dec) | 4 |

The Freepik and Vecteezy (free photos only) run stayed under its 13,000-credit cap. Per-site detail is in `credits_by_phase_site.csv`.

## Safe claims

- "About 46% of Adobe Stock's library is flagged as AI in Adobe's filter (contributor labels plus Adobe's own detection) (11 Dec 2026, lower bound). For images only (photos, illustrations, vectors) it is 47.7%."
- "Across our 1,000 commercial keywords, the median Adobe Stock photo search has about 39% of results flagged as AI."
- "Freepik and Vecteezy (free photos only) come in higher, at a median of about half of photo results flagged as AI across our 200 commercial keywords."
- "Most of that AI sits deeper in the results. Across our 200 commercial keywords, a median of about 10% of Adobe's first 100 results are flagged as AI, against 44% of the full result set."
- "AI is least common in searches for people and real places, and most common for interiors, holidays and tech concepts."
- "Adobe Stock's images are flagged as AI at a similar level to the 47.85% Robert Kneschke reported in April 2025."

## Claims to avoid

- "X% of stock photos **are** AI." We only see what is flagged, and unflagged AI is missed. Say "flagged as AI" and "at least".
- "Labelled AI." Use "flagged as AI".
- "AI share on Adobe is falling since 2025." One snapshot, possibly different scope.
- "Dreamstime has the least AI." Its method differs.
- "Vecteezy has more AI than Adobe." Vecteezy is free photos only.
- "Shutterstock / 123RF have little AI." They were dropped for lack of a usable filter, not measured.
- "Buyers mostly download AI images." Nothing here measures downloads.
- "What buyers see." Our keywords are not weighted by search volume. Say "median across our 1,000 (or 200) commercial keywords".
- Anything about Freepik on 1,000 keywords. It was measured on the 200-keyword subset only.

## Draft hooks (numbers from this study)

**Blog**
> Almost half of Adobe Stock (46%) is now flagged as AI in Adobe's filter (contributor labels plus Adobe's own detection). But far less of it appears up front: across our 200 commercial keywords (all content), a median of 44% of a keyword's full result set is flagged as AI, against 10% of its first 100 results. We counted searches across four stock sites to see how much synthetic imagery is in the results, and where it sits.

**LinkedIn**
> We checked 200 commercial stock-photo keywords. On Adobe Stock, a median of 44% of a keyword's full result set is flagged as AI, but only 10% of its first 100 results (all content). On Freepik it's 42% vs 8%. The AI share is real, but the default ranking puts far fewer AI-flagged images in the first 100 results. Lower-bound numbers; method and data below.

**Reddit r/photography**
> I counted how many stock "photos" are flagged as AI, using each site's own filter, using the median across the same 200 commercial keywords. Photos only: Freepik 50%, Vecteezy (free photos only) 48%, Adobe Stock 39%. Dreamstime's AI-only filter gives 9%, but it's a different method. Searches about people and real places are the least affected; "minimalist interior" is 91% flagged as AI on Adobe. These are lower bounds: unlabelled AI isn't counted. Full method and CSVs in the post.

---
*Sources: Synthetic Stock Index, public search pages fetched 11–12 Dec 2026 via ScrapeOps (US). Baseline: Robert Kneschke's Adobe Stock tracking, as reported by PetaPixel (47.85% AI, 8 April 2025).*
