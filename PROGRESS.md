# Build Progress Log

Tracks every step from PROPOSAL.md. When every box is checked, the project is complete.
See PROPOSAL.md for full design rationale and technical detail on each step.

---

## Phase 1 — Wyoming Base Map

**Goal:** Working, deployed map of Wyoming public lands with interactive legend and hover highlighting.

### Already complete (pre-progress-doc)
- [x] PAD-US data pipeline: `scripts/gdb_to_geojson.py` — GDB zip → GeoJSON via pyogrio
  - Added `Des_Tp` field (designation type code: "WA", "IRA", "WSA", etc.) to `KEEP_FIELDS`
  - Frontend `DES_TP_LABELS` lookup table expands codes to full names ("Wilderness Area", etc.)
  - GeoJSON, MBTiles, and PMTiles rebuilt with `Des_Tp` included (2026-05-05)
- [x] Python venv at `scripts/venv/` with pyogrio + geopandas
- [x] Tippecanoe (WSL) + PMTiles CLI — GeoJSON → MBTiles → PMTiles
- [x] Wyoming PMTiles generated: `data/pad-us-wy.pmtiles` (29.7 MB, zoom 4–14, layer "padus")
- [x] MapLibre GL JS v5.24.0 + PMTiles JS v4.4.1 wired up (SRI hashes on both)
- [x] OpenFreeMap base tiles
- [x] Agency color-coded fill layer (`Mang_Name` → color via `match` expression)
- [x] Outline layer
- [x] Legend panel with per-agency checkboxes
- [x] Select / Deselect All toggle button
- [x] Hover highlighting: hovered agency brightens statewide, others dim
- [x] Legend row highlights to match hovered agency
- [x] Git repo initialized: `github.com/jlessuk/land-map`
- [x] `.gitignore` excludes large data files, secrets, venv

### Remaining steps

- [x] **1.7 — Hover tooltip** _(2026-05-05)_
  - Custom `#tooltip` div follows cursor immediately (no debounce, no size threshold)
  - Shows `Unit_Nm` (bold) + full agency label (muted); edge-aware positioning
  - Parent context line ("within Bighorn National Forest") shown when top feature is a `Category=Designation` polygon overlying a Fee/Proclamation polygon — uses `findParentUnit(e.features)`
  - `hideTooltip()` called on `mouseleave` and when cursor leaves fill layer
  - _Test: hover Cloud Peak Wilderness → shows "within Bighorn National Forest"; hover BLM parcel → no parent line_

- [x] **1.8 — Click panel** _(pre-existing, confirmed 2026-05-05)_
  - Full info panel already implemented: slides in from right, shows unit name, agency badge (colored), acreage, state
  - Parent context ("within Bighorn National Forest") shown below title for Designation polygons — uses `queryRenderedFeatures` at click point so all overlapping polygons are available
  - `findParentUnit()` shared helper: checks if top feature is Designation, finds underlying Fee/Proclamation sibling with different Unit_Nm
  - Handles empty state gracefully ("No coverage yet") when story data files are absent
  - `Promise.all` for data files now has `.catch(() => null)` guard — no silent failures during local dev
  - Close button, Escape key, and click-on-empty all close panel
  - Selected unit gets persistent white outline (`padus-fws-selected` layer)
  - Foundation for Phase 3: story cards section already wired, waits on `stories.json`

- [x] **1.9 — Production deploy** _(2026-05-05)_
  - Uploaded `pad-us-wy.pmtiles` to Cloudflare R2 bucket with public dev subdomain and CORS policy.
  - Refactored `index.html` into a Vite + Vanilla ES modules setup (`app.js`, `map.js`, `ui.js`, `data.js`, `state.js`) for long-term maintainability.
  - Updated map tile URL in `src/map.js` to point to the live R2 URL.
  - Deployed to Cloudflare Pages using GitHub integration (auto-builds on push).
  - _Test: live Pages URL loads, all interactions work, no localhost references remain_

- [x] **1.10 — Commit and document** _(2026-05-05)_
  - Committed all Phase 1 code to GitHub (`github.com/jlessuk/land-map`).
  - Added `.claude/` to `.gitignore` to prevent git submodule conflicts during Cloudflare builds.
  - Note exact pipeline commands used for Wyoming so any state can repeat them:
    ```
    # 1. GDB → GeoJSON
    scripts/venv/Scripts/python.exe scripts/gdb_to_geojson.py data/<STATE>.zip data/pad-us-<st>.geojson
    # 2. GeoJSON → MBTiles (WSL)
    tippecanoe -o data/pad-us-<st>.mbtiles -z14 -Z4 -l padus --drop-densest-as-needed data/pad-us-<st>.geojson
    # 3. MBTiles → PMTiles (WSL)
    pmtiles convert data/pad-us-<st>.mbtiles data/pad-us-<st>.pmtiles
    # 4. Delete intermediate MBTiles
    rm data/pad-us-<st>.mbtiles
    ```

---

## Phase 2 — At-Risk Border Layer

**Goal:** Spectrum of risk-level outlines driven by real legislation and BLM administrative data.

- [x] **2.1 — MapLibre risk layer (rendering first, data second)** _(2026-05-05)_
  - Removed old Phase 1 `padus-story-*` map layers and the "Stories" legend section.
  - Added `at-risk.geojson` source and separated the border styling into multiple line layers (`padus-risk-casing`, `padus-risk-border-solid`, `padus-risk-border-dashed`, `padus-risk-border-dotted`) to successfully circumvent MapLibre's limitation of not supporting data-driven `line-dasharray` properties.
  - Forced `risk_level` to evaluate as a string using `["to-string", ["get", "risk_level"]]` in `match` expressions to prevent MapLibre validation crashes caused by mixed data types.
  - Created `public/data/at-risk.geojson` populated with 7 dummy polygons located centrally in Wyoming to visually test all 7 risk levels.
  - Replaced the "Stories" legend in `src/ui.js` with a 7-style "At-Risk Parcels" legend and a visibility toggle tied to `state.showRiskLayer` which seamlessly updates the map via `applyVisibility()`.
  - _Test: all 7 border styles render correctly at different zoom levels_

- [x] **2.2 — PAD-US unit name index builder** _(2026-05-05)_
  - Created `scripts/build_name_index.py` utilizing `geopandas` to parse the 59MB `pad-us-wy.geojson` file.
  - Aggregated 20,237 unique named units, calculating the managing agency, cumulative acreage, feature counts, and a master bounding box encompassing all constituent polygons.
  - Handled empty or "Unknown" unit names by deliberately discarding them, which resulted in safely dropping only 1 unnamed feature totaling 1,255 acres.
  - Outputted the highly optimized dictionary to `data/unit-name-index.json`.
  - _Test: index contains expected Wyoming units (Bridger-Teton, Thunder Basin, Grand Teton, etc.)_

- [x] **2.3 — BLM NLCS baseline disposal layer** _(2026-05-05)_
  - Created `scripts/build_baseline_disposal.py`: loads `data/pad-us-wy.geojson`, subtracts NLCS
    protective designations (WA, WSA, NM, ACEC, NCA, WSR, NRA, RNA, NWR, etc.) from each BLM
    Fee unit's geometry using geopandas spatial difference, simplifies at 500m, drops parts < 2km².
  - Created `scripts/update_at_risk.py`: general-purpose merge tool — replaces all features of a
    given `risk_level` in `public/data/at-risk.geojson` while preserving other levels unchanged.
  - Output: 10 Wyoming BLM field offices added as Baseline risk level (1.9MB total, compresses
    to ~500KB in transit). Rawlins FO: 3.5M acres; Rock Springs FO: 3.6M acres; etc.
  - Note: this is a conservative proxy (all unprotected BLM land) rather than BLM RMP disposal
    designations specifically — will be refined in a later pass when RMP data is sourced.
  - `data/baseline-disposal-wy.geojson` excluded from git (raw pipeline output); `public/data/at-risk.geojson` committed.
  - _Test: BLM field offices appear on map with dotted gray Baseline styling_

- [x] **2.4 — Congress.gov API fetcher** _(2026-05-05)_
  - `scripts/fetch_bills.py`: fetches all 119th Congress bills updated in lookback window,
    filters by 20 land-related title keywords (local filter — Congress.gov `query` param
    does not actually filter results), deduplicates by bill ID.
  - Requires free API key from https://api.congress.gov stored in `.env` as `CONGRESS_API_KEY`.
  - 30-day test: 4,189 total bills → 45 land-related bills → `data/bills-raw.json` (23 KB)
  - Daily pipeline usage: `--hours 24` for production cron
  - _Test: 45 relevant bills returned for past 30 days, no rate limit errors, no false positives_

- [x] **2.5 — Bill text extractor + name matcher** _(2026-05-05)_
  - `scripts/match_bills.py`: for each bill in `bills-raw.json`, fetches detail + text versions
    via Congress.gov API (2 calls), then downloads XML and strips tags for plain-text search.
  - Searches all PAD-US unit names from `unit-name-index.json` — exact match (confidence 1.0)
    and fuzzy match (normalised punctuation, confidence 0.8). Only matches units managed by
    BLM, USFS, NPS, FWS, USBR, DOD (agency filter eliminates CITY/NGO/OTHS false positives).
    Min name length 10 chars. Detects PLSS patterns (T.N R.W / Sec. N, T.N) for manual review.
  - 30-day test: 45 bills → 8 with matches → `data/pending-review.json` (7.7 KB)
  - Key results: HJRES-130 + SJRES-89 both match "Buffalo Field Office" (BLM WY, CRA disapproval);
    HJRES-130 became Public Law 119-51. SJRES-61 matches "Miles City Field Office" (BLM MT).
  - _Test: HJRES-130 (known BLM Wyoming bill) correctly matched; generic phrases no longer match_

- [x] **2.6 — Risk level classifier** _(2026-05-05)_
  - `scripts/classify_risk.py`: maps `latest_action` text to risk level 1–5 via regex rules.
  - Escalation: CRA joint resolutions min level 2; calendar placement bumps level 1 → 2;
    must-pass rider keywords → min level 3; companion bill (same unit in both chambers) → +1.
  - Companion detection: "Buffalo Field Office" appears in both SJRES-89 (Senate) and
    HJRES-130 (House) → escalated by 1. HJRES-130 correctly classified level 5 (enacted).
  - Writes risk_level + risk_label back into pending-review.json in-place.
  - _Test: S-2881 "Ordered to be reported" → level 2 ✓; HJRES-130 "Became Public Law" → level 5 ✓_

- [x] **2.7 — Human review script** _(2026-05-05)_
  - `scripts/review_at_risk.py`: interactive CLI steps through matched units in
    `pending-review.json`, shows bill title, risk level, action, and match context.
  - Controls: a/y=accept, r/n=reject, s=skip, q=quit, ?=context. Idempotent — already-
    reviewed entries skipped on re-runs.
  - Accepted -> `data/reviewed-matches.json`; rejected -> `data/false-positives.json`.
  - PLSS-only entries listed separately at end for manual identification.
  - _Test: CLI renders correctly, accept/reject/skip/quit all work, files save correctly_

- [x] **2.8 — at-risk.geojson generator** _(2026-05-05)_
  - `scripts/generate_at_risk.py`: loads reviewed-matches.json, deduplicates by unit (keeps
    highest risk level), dissolves PAD-US geometries with same morphological closing logic as
    build_test_at_risk.py, writes production public/data/at-risk.geojson.
  - Buffalo Field Office: Level 5 (Active, Public Law 119-51), 1464->117 parts after closing.
  - Miles City Field Office: Level 2 (Elevated), 92->20 parts. WY PAD-US contains parcels
    managed by this Montana-based BLM office along the state border.
  - _Test: valid GeoJSON, 2 features written, loads in browser correctly_

- [x] **2.9 — BLM ePlanning monitor** _(2026-05-05)_
  - BLM ePlanning portal has no public API (fully client-side Power Apps Portal).
  - Pivoted to **Federal Register API** (`federalregister.gov/api/v1`) — captures all formal
    BLM NEPA publications (NOIs, scoping notices, draft/final EIS, RODs) which cover every
    formal disposal proposal. Equivalent coverage, machine-readable, completely free.
  - `scripts/fetch_eplanning.py`: queries Federal Register for BLM disposal/RMP/EIS documents
    (11 search terms, 90-day lookback by default), deduplicates by document number, secondary
    filter for disposal-relevance. Writes `data/eplanning-raw.json`.
  - `scripts/match_eplanning.py`: matches Federal Register docs against unit-name-index.json
    (exact + fuzzy), appends non-duplicate "Administrative" (risk_level=1) entries to
    `data/reviewed-matches.json`. No separate review gate needed (official publications).
  - `scripts/generate_at_risk.py` updated: now auto-selects national GeoJSON if present,
    falls back to Wyoming for local dev.
  - _Test: run fetch_eplanning.py → eplanning-raw.json has >0 docs; run match_eplanning.py →
    any matched Wyoming units appear in reviewed-matches.json with risk_level=1_

- [ ] **2.10 — GitHub Actions automation**
  - `.github/workflows/update-at-risk.yml`: daily cron → fetch → match → classify → generate → R2
  - High-confidence matches auto-publish; low-confidence queue for review
  - _Test: manual trigger → full pipeline under 5 min → R2 updates → map reflects changes_

---

## Phase 3 — News Pin Layer

**Goal:** Clickable dot markers where active news coverage exists, linked to specific land units.

- [ ] **3.1 — RSS source list**
  - Curate 8–12 feeds: High Country News, Wilderness Society, Conservation Lands Foundation, Center for Western Priorities, National Wildlife Federation, BLM news, USFS news
  - Store as `scripts/rss-sources.json` (hardcoded, never external)
  - _Test: manually fetch each feed → valid RSS/Atom_

- [ ] **3.2 — RSS fetcher**
  - `scripts/fetch_news.py`: fetches all feeds, deduplicates by URL, outputs `data/stories-raw.json`
  - _Test: >0 stories returned, no duplicate URLs_

- [ ] **3.3 — Geographic tagger**
  - `scripts/tag_stories.py`: scans title + description against unit name index
  - Outputs `data/stories-tagged.json`; unmatched stories discarded
  - _Test: known Bridger-Teton story → correct tag; generic story → discarded_

- [ ] **3.4 — stories.json generator + review gate**
  - `scripts/generate_stories.py`: joins tagged stories with unit centroids → `data/stories.json`
  - Lightweight CLI review step
  - _Test: valid GeoJSON points, correct lat/lng for each unit_

- [ ] **3.5 — Pin layer in MapLibre**
  - `padus-news` symbol layer: dot markers, clustered at low zoom
  - Click → panel shows title, source, date, link
  - _Test: pins over correct areas; clustering at zoom 5; individual at zoom 10+_

- [ ] **3.6 — GitHub Actions automation**
  - `.github/workflows/update-news.yml`: daily cron → fetch → tag → generate → R2
  - _Test: manual trigger → `stories.json` on R2 updates_

---

## Phase 4 — UX Polish & Advocacy Features

**Goal:** Shareable, actionable, credible enough for journalists and advocates.

- [ ] **4.1 — Click panel enrichment**
  - `data/unit-descriptions.json`: plain-language descriptions for top 50 Wyoming units
  - Panel shows: name, agency, acreage, category, description, risk level, related news
  - _Test: click Bridger-Teton → description appears; unnamed BLM parcel → graceful fallback_

- [ ] **4.2 — Mobile layout**
  - Legend collapses to toggle button on small screens
  - Click panel slides up from bottom on mobile
  - _Test: iPhone Safari, Android Chrome_

- [ ] **4.3 — Embed code**
  - "Share / Embed" button copies `<iframe>` snippet to clipboard
  - _Test: embed in plain HTML page, tiles load via R2 CORS headers_

- [ ] **4.4 — Active comment period links**
  - `data/comment-periods.json`: scraped from BLM ePlanning, updated by pipeline
  - "Submit a Comment →" link in click panel when active period exists
  - _Test: one active Wyoming comment period → link appears in correct panel_

- [ ] **4.5 — Representative lookup**
  - Click panel links to correct House member + Senators on congress.gov for parcel's state
  - No personal data, no API key, direct links only
  - _Test: click Wyoming parcel → links point to correct WY delegation_

---

## National Expansion — COMPLETE

- `pad-us-national.geojson` built from 50 state GDB zips via `scripts/build_national_geojson.py`
  - State zips downloaded manually from https://www.sciencebase.gov/catalog/item/6759abcfd34edfeb8710a004
  - Missing states: AZ, IA, NH, WI (not downloaded yet — script skips gracefully)
  - Antimeridian-crossing features (Alaska Maritime NWR, Aleutian Islands WA, Papahanaumokuakea) filtered in `src/map.js` `BAD_GEOMETRY_UNITS` until pipeline is fixed
- `pad-us-national.pmtiles` (1117 MB) built with tippecanoe and uploaded to R2
- `src/map.js` tile URL updated to `pad-us-national.pmtiles`
- Map opens at continental US center (`-98.5, 39.5`, zoom 4)

**To re-run pipeline after adding missing states:**
```bash
# Windows
scripts/venv/Scripts/python.exe scripts/build_national_geojson.py

# WSL — write mbtiles to /tmp to avoid OneDrive SQLite issues
cd "/mnt/c/Users/jonah/OneDrive/Desktop/Land Map"
tippecanoe -o /tmp/pad-us-national.mbtiles -z14 -Z4 -l padus \
    --drop-densest-as-needed data/pad-us-national.geojson
pmtiles convert /tmp/pad-us-national.mbtiles data/pad-us-national.pmtiles
rm /tmp/pad-us-national.mbtiles
# Then upload pad-us-national.pmtiles to R2
```

`scripts/generate_at_risk.py` auto-detects national GeoJSON if present.

---

## Phase 4 — Visual Rendering Improvements _(2026-05-06)_

### At-Risk Layer Overhaul

- **Diagonal hatch patterns** replace solid/bordered fills as the primary at-risk indicator.
  - All 126 agency × risk-level combinations (18 agencies × 7 levels) pre-generated at load time via HTML5 `<canvas>` into 64×32 px tiled images registered with `map.addImage()`.
  - Stripe color = risk severity (soft coral scale: `#F0B87A` → `#E06060`); base color = managing agency (same palette as main fill layer). Thin stripes (10% coverage) keep the agency color dominant.
  - `pixelRatio: 4` pins the physical stripe size on screen regardless of zoom level — no densification as you zoom in.

- **Dual-zoom hatch morphing:**
  - `padus-risk-blob` (simplified curvy dissolved shapes from `at-risk.geojson`): hatched, visible at national zoom (4–6), fades out by zoom 8.
  - `padus-exact-risk-fill` (exact PMTiles checkerboard parcels): same hatch, fades in from zoom 6, fully visible by zoom 8.
  - `padus-exact-risk-border`: subtle risk-colored line traces exact parcel boundaries, fades in at zoom 6–8.
  - No blob borders — soft hatch fills only at distance.

- **`generate_at_risk.py` updated:** morphological-close simplification now uses `simplify(50)` instead of `simplify(800)` to preserve the natural curvy blob shape rather than harsh low-vertex polygons.

### Parcel Z-Ordering

- `fill-sort-key: -GIS_Acres` added to `padus-fill` layout. MapLibre draws higher sort keys on top, so smaller parcels always render above larger neighbors.
- Ensures Cloud Peak Wilderness is always visible above Bighorn National Forest, small BLM checkerboard parcels appear above surrounding NFS land, etc.
- Click still works on underlying larger parcel by clicking outside the smaller one.

### Fill Opacity Tuning

- `fill-opacity` settled at **0.75** (default) / **0.85** (hovered agency) / **0.15** (dimmed non-hovered).
- 0.75 is the practical sweet spot:
  - Basemap (roads, terrain, labels) visible through all fills.
  - Same-agency subdivisions (Wilderness inside National Forest) stack to a naturally richer shade — readable as "designation within."
  - Cross-agency overlaps: smaller parcel color dominates (75% of smaller, 25% bleed of larger) — acceptable given WebGL compositing constraints.
  - True per-pixel agency isolation is not achievable in MapLibre without pre-compositing geometries in the pipeline.

### Selection Outline

- `padus-fws-selected` dynamically updates `line-color` to match the clicked parcel's risk level color (Level 5 = `#FF0000`, etc.) instead of a static white.
- Layer always renders at the very top of the stack via `beforeId: "padus-fws-selected"` insertion point.

