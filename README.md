# US Public Lands at Risk

The first centralized news and threat tracker for US federal land. The goal: anyone who hikes, hunts, camps, ranches, or lives near public land should be able to open this map, see what's happening to the land they use, and know exactly who to call or write to do something about it.

**Live map:** https://land-map.pages.dev

---

## Vision

Three questions drive the product:

1. **What's happening to this land?** News articles, in plain language, tell the story better than raw legislation. A story saying "BLM proposes selling 500,000 acres of Utah rangeland" is more useful to most people than reading the bill text. The core of the MVP is surfacing that coverage, matched to the specific polygons on the map.

2. **How threatened is it, and by whom?** Where we can, we connect stories and actions to specific bills, agencies, and legislators — so users have a direct line to accountability, not just awareness.

3. **What is this land actually used for?** Drilling, grazing, recreation, timber, conservation? This context makes threats legible. A mining proposal means something different on a wilderness study area than on an active oil field. This is a future dimension — data exists but requires work to surface cleanly.

---

## MVP definition

The MVP is a working news layer: readers visit the map, see pins on the land that's in the news, click a pin, read the story, and find out who manages that land and who represents them. Everything else — legislative tracking, use-type overlays, GitHub Actions automation — is secondary to shipping that.

**Priority order:**
1. **News pipeline** — fetch articles → match to land units → show pins on map ← build this next
2. **Legislative pipeline** — already partially built; deprioritized until news MVP ships. Reading bill text to extract land names is genuinely hard; news articles use plain language and are easier to match accurately.
3. **Land use data** — what is each parcel used for? Possible sources: BLM RMP documents, USFS forest plans, Recreation.gov activity data. Deferred until news and legislative pipelines are stable.

---

## What's on the map now

**Base layer** — 652,827 land units from PAD-US (USGS), colored by managing agency (BLM, USFS, NPS, FWS, Tribal, etc.). Served as PMTiles from Cloudflare R2.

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
src/                        Frontend (Vite + Vanilla JS)
  app.js                    Entry point — boots data, UI, map
  map.js                    MapLibre setup, layers, hover/click handlers
  ui.js                     Info panel, legend, tooltip
  risk-list.js              At-risk units floating panel
  data.js                   Agency colors/labels, PAD-US field helpers, data loader
  state.js                  Shared app state (hidden agencies, hovered unit, etc.)
  congress.js               Bill URL builder, threat type labels/colors
  style.css

scripts/                    Data pipeline (Python 3, venv at scripts/venv/)

  — News pipeline (build next) —
  fetch_news.py             Fetch RSS feeds from conservation/land news sources
  tag_stories.py            Match story text to PAD-US unit names
  generate_stories.py       Join matches to unit centroids → stories.json

  — Legislative pipeline (partially built, lower priority) —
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

upload-worker/              Cloudflare Worker for large R2 uploads (>300MB)
  index.js
  wrangler.toml

public/data/                Static files served to the browser
  at-risk.geojson           At-risk unit boundaries + risk metadata  ← pipeline output
  units-wy.json             Unit descriptions (Wyoming only, for info panel)
  stories.json              News stories matched to land units  ← pipeline output (empty now)
  stories-by-unit.json      Story → unit mapping  ← pipeline output (empty now)

data/                       Local pipeline staging — gitignored, never commit
  pad-us-national.geojson   Full national PAD-US (652k features, ~3GB)
  unit-name-index.json      Unit name → agency/bbox lookup (built by build_name_index.py)
  bills-raw.json            Raw Congress.gov fetch output
  pending-review.json       Matched bills awaiting review
  reviewed-matches.json     Accepted matches — source of truth for the at-risk layer
  false-positives.json      Rejected matches (used to tune the matcher)

run_all.bat                 Runs the full legislative pipeline locally (steps 1–5)
```

---

## Local dev

**Start the dev server:**
```
npm run dev
```
Opens at http://localhost:5173. Tiles load from Cloudflare R2 — no local PMTiles file needed.

**Python venv** (one-time setup):
```
python -m venv scripts/venv
scripts\venv\Scripts\pip install geopandas pyogrio requests feedparser
```

**`.env` file** (create at project root, never commit):
```
CONGRESS_API_KEY=<key from api.congress.gov — free>
UPLOAD_SECRET=<shared secret matching the upload-worker>
```

---

## Running the legislative pipeline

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

## How the legislative pipeline works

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
- [x] 12 at-risk units on map (6 enacted / 1 elevated / 5 watch)
- [x] Floating at-risk units panel: always open, click to fly + open info panel
- [x] Info panel: threat type badge, bill details, Congress.gov link, state representative lookup

### MVP — News layer (build next)
- [ ] `scripts/fetch_news.py` — fetch RSS feeds from ~10 conservation/public lands outlets
- [ ] `scripts/tag_stories.py` — match story text to PAD-US unit names (same index, same fuzzy logic as the bill matcher)
- [ ] `scripts/generate_stories.py` — join matches to unit centroids, write `public/data/stories.json`
- [ ] Map layer — clickable story pins, clustered at low zoom, panel shows headline/source/date/link
- [ ] GitHub Actions — daily cron to keep news fresh automatically

### After MVP
- [ ] Legislative pipeline automation — GitHub Actions daily cron, flags new matches for human review
- [ ] Land use data — what is each parcel used for? (BLM RMP documents, USFS forest plans, Recreation.gov)
- [ ] Mobile layout
- [ ] Embed code

---

## Infrastructure

| Service | Use | Free tier limit |
|---|---|---|
| Cloudflare R2 | PMTiles + GeoJSON hosting | 10 GB storage, 10M reads/month |
| Cloudflare Pages | Frontend hosting | 500 builds/month |
| GitHub Actions | Pipeline automation | Unlimited (public repo) |
| Congress.gov API | Bill text + status | Free with API key |
| OpenFreeMap | Base map tiles | Free, no key required |

R2 public URL: `https://pub-bdc2c7b1ac9a4433b370860680b9321f.r2.dev/`
