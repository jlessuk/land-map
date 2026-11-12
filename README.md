# US Public Lands at Risk

The first centralized news and threat tracker for US federal land. The goal: anyone who hikes, hunts, camps, ranches, or lives near public land should be able to open this map, see what's happening to the land they use, and know exactly who to call or write to do something about it.

**Live map:** https://land-map-6cd.pages.dev — currently serves `master` (draws all 652,827 units; checked 2026-11-12). The D1 story architecture, review queue and endangered-only filter described below live on the `endangered-only` branch and are **not deployed yet**.

---

## Vision

Three questions drive the product:

1. **What's happening to this land?** News articles, in plain language, tell the story better than raw legislation. A story saying "BLM proposes selling 500,000 acres of Utah rangeland" is more useful to most people than reading the bill text. The core of the MVP is surfacing that coverage, matched to the specific polygons on the map.

   **This is deliberately not a big-data engine.** Federal land stories don't arrive on a daily drip — they come in waves around a specific issue (a monument boundary fight, a leasing proposal). Research is done externally, in Claude Cowork sessions, matched to specific units and summarized by hand (see [`COWORK-BRIEF.md`](COWORK-BRIEF.md)), then imported here as finished data. The app's value — and where active work goes — is a clear, well-curated presentation of what's actually worth showing, not the plumbing that gathers it.

2. **How threatened is it, and by whom?** Where we can, we connect stories and actions to specific bills, agencies, and legislators — so users have a direct line to accountability, not just awareness.

3. **What is this land actually used for?** Drilling, grazing, recreation, timber, conservation? This context makes threats legible. A mining proposal means something different on a wilderness study area than on an active oil field. This is a future dimension — data exists but requires work to surface cleanly.

---

## MVP definition

The MVP is a working news layer: readers visit the map, see pins on the land that's in the news, click a pin, read the story, and find out who manages that land and who represents them. Everything else is secondary to making that work well.

**Current focus: presentation, not pipeline.** Research (finding stories, matching them to a unit, writing the summary) happens externally in Claude Cowork sessions and comes back as finished data — see [`COWORK-BRIEF.md`](COWORK-BRIEF.md) for the brief given to those sessions and the exact data shape expected back. All active work in this repo goes toward the map UI (pins, clusters, popups, info panels) and the tooling to import that research cleanly.

**Data architecture:** story data lives in Cloudflare D1, not in this repo. GitHub holds code only. The `land-map-upload` Worker's `/ingest` and `/approve` endpoints write to D1 as `status='pending'`/`'approved'` respectively. Nothing reaches the live map until a story is approved. The automated discovery pipeline (`fetch_news.py` → `generate_stories.py` → GitHub Actions cron) still works and still feeds `/ingest`, but is no longer the primary way stories arrive — see [How the news pipeline works](#how-the-news-pipeline-works). This replaced an earlier design where the pipeline committed generated JSON straight to git and triggered a full Pages rebuild per story.

**Legislative pipeline — frozen.** Fully built and working, but hidden behind `RISK_LAYER_ENABLED = false`. It turned out to be more complex than it was worth — reading raw bill text to extract land names produces noisy matches for comparatively little value next to plain-language news coverage. No further work is planned; it's parked, not deleted. See [How the legislative pipeline works](#how-the-legislative-pipeline-works) below for what exists if it's ever revisited.

**Land use data** — not started, deferred indefinitely.

**Showing only endangered units (the product).** `buildVisibilityFilter()` in `src/map.js` restricts `padus-fill`/`padus-outline` to units present in `state.storiesByUnit` (units with at least one matched news story). To go back to drawing all 652,827 units, set `SHOW_ALL_UNITS = true` in `src/state.js` — that drops the filter clause (it does not bring back the old news pin/cluster layer). The complete pre-change map is preserved at git tag `all-units-v1` (master as of 2026-11-12). Status: this work lives on the `endangered-only` branch and is not yet merged into `master`, so the live site still runs the old all-units, news-from-git version (see [Live map](#us-public-lands-at-risk) above). D1 was seeded on 2026-11-12 with 10 reviewed stories (Yosemite, Bears Ears, Big Bend, Chaco Canyon, Izembek, Arctic Refuge, Shoshone NF, Black Hills NF, Organ Pipe Cactus, Superior NF), so the branch no longer deploys to a blank map. Remaining merge step: PR → `master`.

---

## What's on the map now

**Base layer** — PAD-US (USGS) land units, colored by managing agency (BLM, USFS, NPS, FWS, Tribal, etc.). Served as PMTiles from Cloudflare R2. By default only units with a matched news story are drawn (`SHOW_ALL_UNITS = false`, see note above). The live site still runs `master`, which draws all 652,827 units.

**At-risk layer** — Units with manually confirmed legislative threats, outlined by severity. The legislative pipeline is partially built but not automated; these were entered by hand.

| Level | Label | Trigger |
|---|---|---|
| 1 | Watch | Bill introduced |
| 2 | Elevated | Passed committee |
| 3 | High | Passed one chamber |
| 4 | Critical | Enrolled / presented to President |
| 5 | Active | Enacted into law |

**Currently tracked (as of 2026-05-06):**

| Unit | Agency | Level | Bill / Law |
|---|---|---|---|
| Arctic National Wildlife Refuge | FWS | 5 Active | HJRES-131 / PL 119-52 — Coastal Plain oil leasing restored |
| Superior National Forest | USFS | 5 Active | HJRES-140 / PL 119-85 — Boundary Waters mining withdrawal reversed |
| Central Yukon Field Office | BLM | 5 Active | HJRES-106 / PL 119-50 — 22M-acre RMP nullified |
| Buffalo Field Office | BLM | 5 Active | HJRES-130 / PL 119-51 — RMP rollback |
| Miles City Field Office | BLM | 5 Active | HJRES-104 / PL 119-48 — RMP rollback |
| North Dakota Field Office | BLM | 5 Active | HJRES-105 / PL 119-49 — RMP rollback |
| Yosemite National Park | NPS | 2 Elevated | HR-4041 — forest management exemptions |
| Harpers Ferry NHP | NPS | 1 Watch | S-2280 — land transfer |
| Talladega National Forest | USFS | 1 Watch | bill pending |
| Capitol Reef National Park | NPS | 1 Watch | bill pending |
| Gateway National Recreation Area | NPS | 1 Watch | bill pending |
| Gateway Arch National Park | NPS | 1 Watch | bill pending |

---

## Repository layout

```
COWORK-BRIEF.md             Brief given to Claude Cowork sessions doing story research —
                             what to gather and the exact data shape to bring back here

src/                        Frontend (Vite + Vanilla JS)
  app.js                    Entry point — boots data, UI, map
  map.js                    MapLibre setup, layers, hover/click handlers
  news.js                   Clustered news-pin layer + click → info panel
  ui.js                     Info panel, legend, tooltip
  risk-list.js              At-risk units floating panel (hidden; RISK_LAYER_ENABLED flag)
  data.js                   Agency colors/labels, PAD-US field helpers, data loader
  state.js                  Shared app state + RISK_LAYER_ENABLED feature flag
  congress.js               Bill URL builder, threat type labels/colors
  style.css
  review.js                 Approval queue page — separate entry point, no maplibre-gl
  review.css

review.html                 Second Vite entry point — the review UI (see vite.config.js)

scripts/                    Data pipeline (Python 3, venv at scripts/venv/)

  — News pipeline —
  fetch_news.py             Search GDELT + Google News RSS, filtered to mainstream outlets → news-raw.json
  generate_stories.py       Publish candidates to D1 (status=pending) + rebuild search-index.json

  — Legislative pipeline (frozen; hidden behind feature flag) —
  fetch_bills.py            Pull recent bills from Congress.gov API
  match_bills.py            Match bill text against PAD-US unit names
  classify_risk.py          Assign risk level 1–5 from bill status
  auto_accept.py            Move exact matches → reviewed-matches.json
  generate_at_risk.py       Dissolve PAD-US geometry → at-risk.geojson

  — Shared utilities —
  upload_to_r2.py           Multipart upload to Cloudflare R2
  gdb_to_geojson.py         One-time: PAD-US GDB zip → GeoJSON
  build_national_geojson.py One-time: combine per-state GeoJSONs into national file
  build_name_index.py       One-time: build unit-name → agency/bbox lookup index

.github/workflows/
  news-pipeline.yml         News pipeline (manual-only; daily schedule disabled 2026-11-12): search → publish to D1 → commit search index if changed

upload-worker/              Cloudflare Worker — R2 uploads + D1 story API (see below)
  index.js
  wrangler.toml
  schema.sql                D1 schema for the stories table (approval queue)

public/data/                Static files served to the browser
  at-risk.geojson           At-risk unit boundaries + risk metadata (legislative pipeline, frozen)
  search-index.json         Compact unit list (name/agency/bounds/state/acres) — powers both
                             the map's search bar and the review UI's unit picker  ← pipeline output
  units-wy.json             Unit descriptions (Wyoming only, for info panel)

  News story data (headline, source, unit match, approval status) lives in
  Cloudflare D1, fetched at runtime from the Worker — not committed here.

data/                       Local pipeline staging — gitignored, never commit
  pad-us-national.geojson   Full national PAD-US (652k features, ~3GB)
  unit-name-index.json      Unit name → agency/bbox lookup (also on R2 for CI)
  news-raw.json             Candidate articles from GDELT + Google News (title/url/source/date only)
  bills-raw.json            Raw Congress.gov fetch output
  pending-review.json       Matched bills awaiting review
  reviewed-matches.json     Accepted matches — source of truth for the at-risk layer

run_news.bat                Runs the full news pipeline locally (steps 1–2)
run_all.bat                 Runs the full legislative pipeline locally (steps 1–5)
```

---

## Local dev

**Start the dev server:**
```
npm run dev
```
Opens at http://localhost:5173. Tiles load from Cloudflare R2 — no local PMTiles file needed. The review queue is at http://localhost:5173/review.html — enter `UPLOAD_SECRET` (from `.env`) as the access key.

**Python venv** (one-time setup):
```
python -m venv scripts/venv
scripts\venv\Scripts\pip install geopandas pyogrio requests feedparser sgmllib3k
```

**`.env` file** (create at project root, never commit):
```
CONGRESS_API_KEY=<key from api.congress.gov — free>
UPLOAD_SECRET=<shared secret matching the upload-worker>
```

---

## Running the news pipeline

```
run_news.bat
```

Or step by step:
```bat
scripts\venv\Scripts\python.exe scripts\fetch_news.py --days 3
scripts\venv\Scripts\python.exe scripts\generate_stories.py
```

`generate_stories.py` publishes candidates straight to D1 as `status='pending'` (via the Worker's `/ingest` endpoint — needs `UPLOAD_SECRET` in `.env`) and rewrites `public/data/search-index.json` locally. New candidates don't appear on the live map until reviewed. If `search-index.json` changed, commit and push it — that's the only file this pipeline still writes to git.

**GitHub Actions automation:** `.github/workflows/news-pipeline.yml` can run this (manual dispatch only — the daily 6 AM UTC schedule is commented out in the workflow while discovery is parked; uncomment `schedule:` to re-enable), then calls the same `/ingest` endpoint. Two one-time setup steps before it can succeed:
```
scripts\venv\Scripts\python.exe scripts\upload_to_r2.py data\unit-name-index.json unit-name-index.json
```
and add `UPLOAD_SECRET` as a GitHub Actions repository secret (Settings → Secrets and variables → Actions).

**Reviewing candidates:** open `/review.html` (locally or on the live site), enter the access key (`UPLOAD_SECRET`), and for each candidate either click through to read it and fill in the unit + summary + tags to approve, or reject it. See [How the news pipeline works](#how-the-news-pipeline-works) for the full endpoint list if you need to call the API directly.

---

## Running the legislative pipeline (frozen — reference only)

Not part of active workflow. Documented for reference only.

```
run_all.bat
```

Or step by step:
```bat
scripts\venv\Scripts\python.exe scripts\fetch_bills.py --hours 24
scripts\venv\Scripts\python.exe scripts\match_bills.py
scripts\venv\Scripts\python.exe scripts\classify_risk.py
scripts\venv\Scripts\python.exe scripts\auto_accept.py
set OGR_GEOJSON_MAX_OBJ_SIZE=0
scripts\venv\Scripts\python.exe scripts\generate_at_risk.py
```

After `generate_at_risk.py` finishes, commit `public/data/at-risk.geojson` and push — Cloudflare Pages redeploys automatically.

**Upload a large file to R2:**
```
scripts\venv\Scripts\python.exe scripts\upload_to_r2.py <local_file> <r2_key>
```

---

## Rebuilding the PAD-US tile pipeline (one-time, WSL required)

Only needed when the underlying land boundary data changes (approximately annually).

```bash
# 1. Download PAD-US state GDB zips from USGS ScienceBase:
#    https://www.sciencebase.gov/catalog/item/6759abcfd34edfeb8710a004

# 2. Convert each state zip to GeoJSON (Windows)
scripts/venv/Scripts/python.exe scripts/gdb_to_geojson.py data/<STATE>.zip data/pad-us-<st>.geojson

# 3. Combine into national GeoJSON (Windows)
scripts/venv/Scripts/python.exe scripts/build_national_geojson.py

# 4. Build unit name index (Windows)
scripts/venv/Scripts/python.exe scripts/build_name_index.py data/pad-us-national.geojson data/unit-name-index.json

# 5. GeoJSON → MBTiles (WSL — write to /tmp, not OneDrive, to avoid SQLite issues)
tippecanoe -o /tmp/pad-us-national.mbtiles -z14 -Z4 -l padus --drop-densest-as-needed data/pad-us-national.geojson

# 6. MBTiles → PMTiles (WSL)
pmtiles convert /tmp/pad-us-national.mbtiles /tmp/pad-us-national.pmtiles

# 7. Upload to R2
scripts\venv\Scripts\python.exe scripts\upload_to_r2.py /tmp/pad-us-national.pmtiles pad-us-national.pmtiles
```

**Known gaps:** AZ, IA, NH, WI state zips not yet downloaded. Alaska features that cross the antimeridian (Arctic NWR coastal plain, Aleutian Islands WA, Papahanaumokuakea) are filtered in `src/map.js → BAD_GEOMETRY_UNITS` until the pipeline handles antimeridian splits.

---

## How the news pipeline works

**Secondary path.** This still runs and still works, but the primary way stories arrive now is manual research from Claude Cowork sessions, imported directly — see [`COWORK-BRIEF.md`](COWORK-BRIEF.md) and the note in [MVP definition](#mvp-definition). This section is kept as reference for the automated path, not as the active workflow.

Discovery is automated; everything that turns a candidate into a real story is manual. There is no automated text-matching step — GDELT and Google News RSS only return title/url/date/source, not article bodies, and even if they did, a meaningful share of results are paywalled or bot-blocked from being scraped (see the design notes below). Rather than fight that, a human reads each candidate and decides what it's about.

```
LAND_TERMS: "national park" OR "national monument" OR "national forest"
            OR "wildlife refuge" OR "public lands" OR "Bureau of Land Management"
MAINSTREAM_OUTLETS: apnews.com, reuters.com, nytimes.com, washingtonpost.com,
                     npr.org, cnn.com, cbsnews.com, nbcnews.com, wsj.com,
                     bloomberg.com, ...(16 total)
      │
      ▼
fetch_news.py          Filters by SOURCE, not keyword: routine park news
      │                 rarely gets picked up by these outlets, so if one
      │                 of them is covering federal land at all, that's
      │                 usually itself the signal something's happening.
      │                 Both GDELT and Google News are queried on LAND_TERMS
      │                 alone, then filtered to MAINSTREAM_OUTLETS in Python
      │                 afterward — NOT restricted at query time. Google
      │                 News' site: operator silently ignores any other
      │                 search term when combined (confirmed by testing —
      │                 not documented anywhere), and GDELT's domainis: OR
      │                 across many domains was never confirmed reliable
      │                 either. Post-filtering on data we already have is
      │                 more trustworthy than either platform's query
      │                 composition. GDELT is best-effort: its 5s/IP rate
      │                 limit gets tripped by both this repo's dev sandbox
      │                 and GitHub Actions runners (shared cloud IP ranges),
      │                 so it fails clean and Google News carries the run.
      │                 Title/url/source/date only, deduped by URL.
      │                 Output: data/news-raw.json
      ▼
generate_stories.py     POSTs candidates to the Worker's /ingest endpoint and
      │                 rebuilds public/data/search-index.json locally.
      ▼
Worker /ingest           INSERT ... ON CONFLICT(url) DO NOTHING into D1.
      │                 New rows land as status='pending', unit_name/summary NULL.
      ▼
D1 `stories` table       Source of truth. status: pending | approved | rejected.
      │
      ▼
review.html               You read the linked article yourself (as a normal
      │                 reader — sidesteps paywalls entirely), then pick the
      │                 unit, write a summary, optionally tag it, and approve.
      │                 Worker /approve/<id> fills in unit_name/agency/bounds/
      │                 summary/tags and flips status → approved.
      ▼
Worker /stories           GET, public, no auth. Returns status='approved' rows.
      │                 Frontend fetches this at runtime — see src/data.js.
      ▼
Map pins                 news.js derives GeoJSON client-side from the fetched
                          stories (one Point per unit, centroid of its bounds).
```

**Worker endpoints** (`upload-worker/index.js`, bound to D1 via `wrangler.toml`):

| Endpoint | Auth | Purpose |
|---|---|---|
| `POST /ingest` | Bearer | Insert candidates as `pending` — url/headline/source/date/query only (called by the pipeline) |
| `GET /stories` | none | Approved stories — what the map renders |
| `GET /pending` | Bearer | Review queue — powers `/review.html` |
| `POST /approve/<id>` | Bearer | Body: `{unit_name, agency, state_nm, total_acres, bounds, summary, tags}` — fills in the story and marks it approved |
| `POST /reject/<id>` | Bearer | Mark a story rejected (stays rejected — re-ingesting the same URL is a no-op) |

Schema: `upload-worker/schema.sql`. Apply/update with:
```
npx wrangler d1 execute land-map-stories --file=upload-worker/schema.sql --remote
```

**Why discovery is Python on GitHub Actions instead of a Worker:** GDELT enforces a hard rate limit (one request per 5 seconds) that's easy to trip from shared/cloud IPs, and needs simple retry/backoff handling that's more natural outside a request-scoped Worker invocation. GitHub Actions gives a full Linux VM for free with no porting effort; only the *output* step (an HTTP POST to `/ingest`) needed to move to Cloudflare.

**Why there's no full-text scraping.** We looked at fetching each candidate's article page directly (via something like `trafilatura`) to get real body text for matching and display. Three problems made that not worth it: paywalls (some outlets, e.g. High Country News, simply won't serve full text to anyone without a subscription — no scraper fixes that), bot detection (larger sites block traffic from known cloud/CI IP ranges, which is exactly what GitHub Actions runners are), and JS-rendered content (some sites need a full headless browser to see any article text at all, which is heavier infrastructure than this project wants to run). A human clicking the link in their own browser has none of these problems, so that's the design: automate finding candidates, not reading them.

---

## How the legislative pipeline works (frozen — reference only)

**This pipeline is frozen.** It works, it's not being actively developed, and it's hidden behind the `RISK_LAYER_ENABLED` flag. Kept here as reference in case it's revisited later, not as a guide for ongoing work.


```
Congress.gov API
      │
      ▼
fetch_bills.py          Pulls bills updated in last N hours matching land keywords.
      │                 Output: data/bills-raw.json
      ▼
match_bills.py          Downloads bill XML, strips tags, searches for PAD-US unit
      │                 names (exact + fuzzy). Filters to BLM/USFS/NPS/FWS/USBR/DOD.
      │                 Output: data/pending-review.json
      ▼
classify_risk.py        Maps latest_action text → risk level 1–5 via regex rules.
      │                 Escalation: CRA resolutions min L2, companion bills +1, etc.
      │                 Annotates pending-review.json in-place.
      ▼
auto_accept.py          Moves exact-match entries → data/reviewed-matches.json.
      │                 Fuzzy matches remain in pending-review.json for manual review.
      ▼
generate_at_risk.py     For each accepted match, dissolves PAD-US polygon(s) by unit
                        name. Complex BLM checkerboard units get morphological closing
                        (buffer +1700m → buffer −1200m) to produce clean outer
                        boundaries. Sanity check rejects dissolves spanning >8° lat
                        (name collision across states).
                        Output: public/data/at-risk.geojson
```

`data/reviewed-matches.json` is the human-curated source of truth. Entries with `"exclude": true` are skipped by the generator (false positives, protective bills). Entries can be added manually for threats the matcher didn't catch.

---

## Roadmap

### Done
- [x] National PAD-US base map (652,827 features, zoom 4–14)
- [x] At-risk border layer (5-level risk spectrum, morphological closing for BLM checkerboard geometry)
- [x] Congress.gov legislative pipeline: fetch → match → classify → auto-accept → generate
- [x] 12 at-risk units tracked (6 enacted / 1 elevated / 5 watch) — hidden behind `RISK_LAYER_ENABLED` flag pending news MVP
- [x] **News pin layer**: clustered orange circles on the map, click pin → info panel with story cards
- [x] Info panel: agency badge, story cards with headline/source/date/tags
- [x] **D1 data architecture** (2026-08-09): story data moved out of git into Cloudflare D1, served live via the Worker's `/stories` endpoint. GitHub Actions no longer commits generated data — only `search-index.json`. Fixes the daily cron silently failing for 3 months (it depended on an R2 file that was never uploaded).
- [x] **Query-based discovery + manual curation** (2026-08-09): replaced the fixed 21-RSS-feed list with search across GDELT + Google News RSS. Dropped automated unit-matching entirely — no source gave reliable full article text to match against, and scraping it ourselves hits paywalls/bot-detection for a meaningful share of outlets. Unit selection, summary, and tags are now a human step.
- [x] **Review UI** (`/review.html`): token-gated queue — read each candidate, pick the unit, write a summary, approve or reject.
- [x] **Source-based filtering** (2026-08-10): first real-world test of the query-based discovery surfaced only narrow, bureaucratic-phrasing hits and missed major national stories (Utah monument status fights, Guadalupe Mountains NP border wall construction) because they weren't phrased the way the threat-keyword queries guessed. Replaced 13 threat-keyword queries with one broad land-type query (`national park`/`monument`/`forest`/`refuge`/`public lands`/BLM), originally restricted to 14 mainstream outlets at query time.
- [x] **Post-filtering, not query-time restriction** (2026-08-13): the query-time restriction above didn't actually work — Google News' `site:` operator silently ignores any other search term when combined (confirmed by testing), so every "mainstream-restricted" query was quietly returning unrestricted, unfiltered results. Also discovered GDELT is unreliable from any cloud/CI environment — its 5-second rate limit is per-IP and shared across every other automated GDELT user on the same cloud provider's IP range, so it fails from GitHub Actions too, not just local testing. Fixed by querying both sources on topic alone and filtering to mainstream outlets in Python afterward, added WSJ + Bloomberg to the outlet list.

### Next (presentation focus)
- [ ] **Reframed workflow** (2026-08-13): stories arrive in waves per-issue, not daily — research moved to external Claude Cowork sessions (brief: [`COWORK-BRIEF.md`](COWORK-BRIEF.md)), imported here as finished data. Active work is map UI, not discovery automation.
- [x] **First reviewed batch in D1** (2026-11-12): 10 stories picked from the old keyword-matched set and approved with hand-written summaries; daily cron disabled (manual dispatch only); `SHOW_ALL_UNITS` flag added in `src/state.js`; old all-units map tagged `all-units-v1`.
- [ ] Tooling to import Cowork-produced research into D1 (bulk version of what `/approve` does one-at-a-time today)
- [ ] Mobile layout
- [ ] Embed code

### Frozen — not scheduled
- Legislative risk layer (`RISK_LAYER_ENABLED = true`) — fully built, deliberately parked. See [MVP definition](#mvp-definition).
- Land use data — what is each parcel used for? (BLM RMP documents, USFS forest plans, Recreation.gov). Not started.

---

## Infrastructure

| Service | Use | Free tier limit |
|---|---|---|
| Cloudflare R2 | PMTiles + GeoJSON hosting | 10 GB storage, 10M reads/month |
| Cloudflare D1 | News story data + approval queue | 5 GB storage, 5M rows read/day, 100k rows written/day |
| Cloudflare Pages | Frontend hosting | 500 builds/month |
| GitHub Actions | Pipeline compute (fetch + tag only — no longer commits data) | Unlimited (public repo) |
| Congress.gov API | Bill text + status | Free with API key |
| OpenFreeMap | Base map tiles | Free, no key required |

R2 public URL: `https://pub-bdc2c7b1ac9a4433b370860680b9321f.r2.dev/`
