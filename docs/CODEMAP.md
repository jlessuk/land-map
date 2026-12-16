# Codebase Map

_Last updated: 2026-12-15_

File-level map of the codebase. Status labels (ACTIVE / PARKED / FROZEN / DORMANT / ONE-TIME) are defined in `docs/OPERATIONS.md`.

## Frontend — map page (`index.html` → `src/app.js`)

### `src/app.js` — ACTIVE
- **Purpose**: entry. `loadData()` → `initUI()` → `initNewsPanel()` → `initMap()` → on map load `initRiskList()` → `initSearch()`.
- **Gotchas**: `initNewsLayer()` (src/news.js) is intentionally not called. With `SHOW_ALL_UNITS = true` (current) every unit is drawn and stories show only in the news and info panels.

### `src/state.js` — ACTIVE
- **Key exports**: `state` (hovered/selected unit, `storiesData`, `storiesByUnit`, `unitsData`), `hidden`, `DEFAULT_HIDDEN`, flags `SHOW_ALL_UNITS` (true), `TERRAIN_ENABLED` (true), `SATELLITE_ENABLED` (true), `RISK_LAYER_ENABLED` (false), `RISK_TAGS`, `agencyLabels`.
- **Depended on by**: every src module.
- **Gotchas**: flags are build-time constants; change + rebuild. `RISK_TAGS` (`sale-risk`, `budget-cut`) drive risk styling for stories.

### `src/config.js` — ACTIVE
- **Key exports**: `WORKER_URL` (story API + review queue), `TILES_URL` (PAD-US PMTiles on R2). **Depended on by**: data.js, map.js, review.js. The only place deployed endpoints are written in `src/`; Python scripts keep their own copies.

### `src/data.js` — ACTIVE
- **Key exports**: `loadData`, `STORIES_API`, `GROUPS`, `agencyColors`, `getAgencyLabel`, `formatDesType`, `DES_TP_LABELS`, `findParentUnit`.
- **Depended on by**: map.js, ui.js, app.js.
- **Gotchas**: `STORIES_API` is built from `WORKER_URL` in `src/config.js`. Unit descriptions come only from `public/data/units-wy.json` (Wyoming). `storiesByUnit` is keyed by `unit_name`, which must equal the PAD-US `Unit_Nm` exactly or the unit won't draw.

### `src/map.js` — ACTIVE (contains FROZEN branches)
- **Key exports**: `initMap`, `getMap`, `buildVisibilityFilter`, `applyVisibility`, `updateSelectedFilter`, `flyToUnit`, `interactiveLayers`.
- **Depended on by**: ui.js, search.js, risk-list.js, news.js.
- **Gotchas**: PAD-US PMTiles stream from R2 (`TILES_URL` in `src/config.js`, z4–14, layer `padus`); layers `padus-fill` / `padus-outline`, selection outline `padus-selected`. Hover is MapLibre feature-state keyed by `promoteId: Unit_Nm` (names aren't unique, see OPERATIONS). Satellite (USGS), terrain + contours (AWS Terrain Tiles via `maplibre-contour`), auto-tilt at zoom ≥ 9, floating label marker on select. Filter = not in `BAD_GEOMETRY_UNITS` (antimeridian units) AND (unless `SHOW_ALL_UNITS`) `Unit_Nm` in `storiesByUnit` AND agency not hidden. All `RISK_LAYER_ENABLED` blocks are FROZEN.

### `src/ui.js` — ACTIVE (contains FROZEN branches)
- **Key exports**: `initUI`, `initLegend`, `openInfoPanel`, `closeInfoPanel`, `showTooltip`, `hideTooltip`.
- **Depended on by**: map.js, news-panel.js, news.js, risk-list.js.
- **Gotchas**: imports `congress.js`, so that FROZEN file can't be removed without editing ui.js. Uses `safeUrl()` for story links.

### `src/search.js` — ACTIVE
- **Key exports**: `initSearch`. Loads `public/data/search-index.json` (~1 MB) at startup, substring match, max 8 results, `flyToUnit()` on click.

### `src/news-panel.js` — ACTIVE
- **Key exports**: `initNewsPanel`. "In the News" feed, newest first; headline click → `openInfoPanel`; summary expands inline.

### `src/news.js` — DORMANT
- **Key exports**: `initNewsLayer`. Clustered story pins at unit-bounds centroids, click → info panel. Not imported anywhere. Candidate for showing small units at national zoom.

### `src/risk-list.js`, `src/congress.js` — FROZEN
- `initRiskList` returns early when `RISK_LAYER_ENABLED` is false (no fetch of `at-risk.geojson`). `congress.js` exports `THREAT_LABELS`, `THREAT_COLORS`, `stateRepUrl`, `billWebUrl`, `formatActionDate`.

### `src/style.css` — ACTIVE
- All map-page styles (~1,000 lines, one file).

## Frontend — review page (`review.html` → `src/review.js`)

### `src/review.js`, `src/review.css` — ACTIVE
- **Purpose**: list `/pending`, read article, pick unit from `search-index.json`, write summary, tick tags, approve/reject.
- **Gotchas**: Worker URL from `src/config.js`. `UPLOAD_SECRET` kept in `sessionStorage` (per tab; old `localStorage` copies are deleted on load). `TAG_OPTIONS` differs from the `docs/COWORK-BRIEF.md` tag vocabulary. No maplibre import (keeps bundle small).

## Worker (`worker/`, deployed as `land-map-upload`)

### `worker/index.js` — ACTIVE
- **Routes**: `GET /stories` (public), `POST /ingest`, `GET /pending`, `POST /approve/<id>`, `POST /reject/<id>`, R2 `/init` `/part` `/complete` (need `?key=`).
- **Gotchas**: Bearer `UPLOAD_SECRET` on all but `/stories`, compared in constant time; fails closed if the secret is unset. CORS `*`; OPTIONS answered before auth. `/stories` returns `PUBLIC_COLUMNS` only (no `query`/`status`/timestamps) with a 5-minute `Cache-Control`. `/ingest` rejects non-arrays, more than 500 items, or items without http(s) `url` + string `headline`, `source` (optional `date`, `query`). `/approve` validates field types and that `bounds` is a JSON string of 4 numbers (a bad value would break story parsing in `data.js` for every visitor). 401s carry CORS headers so the review page can clear a wrong key. `/approve` and `/reject` only update rows still `pending` (else 404), so a decision is never overwritten. R2: `/part` requires `Content-Length` (60 MB cap); keys validated against `SAFE_KEY_RE`; overwriting existing objects is intended (tile replacement). Changes need `npx wrangler deploy` from `worker/`. Tested by `test/worker.test.js`.

### `worker/schema.sql` — ACTIVE
- D1 `stories`: `url` unique, status `pending|approved|rejected`, unit fields nullable until approval. Schema changes need `DROP TABLE` first (see file header).

## Scripts (`scripts/`, run with `scripts/venv/Scripts/python.exe`)
- PARKED: `fetch_news.py` (GDELT + Google News → `data/news-raw.json`), `generate_stories.py` (POST `/ingest`, rewrite `search-index.json`). Runner: `run_news.bat`, `.github/workflows/news-pipeline.yml` (manual only).
- FROZEN: `fetch_bills.py`, `match_bills.py`, `classify_risk.py`, `auto_accept.py`, `generate_at_risk.py`. Runner: `run_legislative.bat`.
- ONE-TIME: `gdb_to_geojson.py`, `build_national_geojson.py`, `build_name_index.py`, `upload_to_r2.py`. No script imports another.
- Dependencies: `scripts/requirements.txt` (pinned).

## Tests and CI
- `test/worker.test.js` — node:test, run with `npm test`. Exercises worker routes against in-memory D1/R2 fakes: auth, public columns + caching, `/ingest` validation, key validation, part size.
- `test/test_legislative.py` — unittest, run with `python -m unittest discover -s test`. Covers `PLSS_PATTERN`, `find_matches`/`normalise` (match_bills.py) and the risk rules (classify_risk.py); imports the FROZEN scripts read-only. One `expectedFailure` documents the "Presented to President." wording gap.
- `.github/workflows/ci.yml` — on push to `master` and PRs: `npm ci`, `npm test`, `npm run build`; `py_compile scripts/*.py`; Python tests. `news-pipeline.yml` is separate (PARKED, manual).
