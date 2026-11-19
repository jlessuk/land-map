# Codebase Map

_Last updated: 2026-11-18_

First stop before exploring code. Update only via `/update-map` or `/where`. Status labels (ACTIVE / PARKED / FROZEN / DORMANT / ONE-TIME) are defined in `CLAUDE.md`.

## Frontend — map page (`index.html` → `src/app.js`)

### `src/app.js` — ACTIVE
- **Purpose**: entry. `loadData()` → `initUI()` → `initNewsPanel()` → `initMap()` → on map load `initRiskList()` → `initSearch()`.
- **Gotchas**: `initNewsLayer()` (src/news.js) is intentionally not called; units are already filtered to story units.

### `src/state.js` — ACTIVE
- **Key exports**: `state` (hovered/selected unit, `storiesData`, `storiesByUnit`, `unitsData`), `hidden`, `DEFAULT_HIDDEN`, `SHOW_ALL_UNITS`, `RISK_LAYER_ENABLED`, `RISK_TAGS`, `agencyLabels`.
- **Depended on by**: every src module.
- **Gotchas**: flags are build-time constants; change + rebuild. `RISK_TAGS` (`sale-risk`, `budget-cut`) drive risk styling for stories.

### `src/data.js` — ACTIVE
- **Key exports**: `loadData`, `STORIES_API`, `GROUPS`, `agencyColors`, `getAgencyLabel`, `formatDesType`, `DES_TP_LABELS`, `findParentUnit`.
- **Depended on by**: map.js, ui.js, app.js.
- **Gotchas**: `STORIES_API` hard-codes the Worker URL. Unit descriptions come only from `public/data/units-wy.json` (Wyoming). `storiesByUnit` is keyed by `unit_name`, which must equal the PAD-US `Unit_Nm` exactly or the unit won't draw.

### `src/map.js` — ACTIVE (contains FROZEN branches)
- **Key exports**: `initMap`, `getMap`, `buildVisibilityFilter`, `applyVisibility`, `applyHover`, `updateSelectedFilter`, `flyToUnit`, `interactiveLayers`.
- **Depended on by**: ui.js, search.js, risk-list.js, news.js.
- **Gotchas**: PAD-US PMTiles stream from R2 (z4–14, layer `padus`); layers `padus-fill` / `padus-outline`. Filter = not in `BAD_GEOMETRY_UNITS` (antimeridian units) AND (unless `SHOW_ALL_UNITS`) `Unit_Nm` in `storiesByUnit` AND agency not hidden. All `RISK_LAYER_ENABLED` blocks are FROZEN.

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
- **Gotchas**: `UPLOAD_SECRET` stored in `localStorage`. `TAG_OPTIONS` differs from the `COWORK-BRIEF.md` tag vocabulary. No maplibre import (keeps bundle small).

## Worker (`worker/`, deployed as `land-map-upload`)

### `worker/index.js` — ACTIVE
- **Routes**: `GET /stories` (public), `POST /ingest`, `GET /pending`, `POST /approve/<id>`, `POST /reject/<id>`, R2 `/init` `/part` `/complete` (need `?key=`).
- **Gotchas**: Bearer `UPLOAD_SECRET` on all but `/stories`. CORS `*`; OPTIONS answered before auth. R2 part limit 60 MB; keys validated against `SAFE_KEY_RE`. `/stories` hits D1 on every request (no caching).

### `worker/schema.sql` — ACTIVE
- D1 `stories`: `url` unique, status `pending|approved|rejected`, unit fields nullable until approval. Schema changes need `DROP TABLE` first (see file header).

## Scripts (`scripts/`, run with `scripts/venv/Scripts/python.exe`)
- PARKED: `fetch_news.py` (GDELT + Google News → `data/news-raw.json`), `generate_stories.py` (POST `/ingest`, rewrite `search-index.json`). Runner: `run_news.bat`, `.github/workflows/news-pipeline.yml` (manual only).
- FROZEN: `fetch_bills.py`, `match_bills.py`, `classify_risk.py`, `auto_accept.py`, `generate_at_risk.py`. Runner: `run_legislative.bat`.
- ONE-TIME: `gdb_to_geojson.py`, `build_national_geojson.py`, `build_name_index.py`, `upload_to_r2.py`. No script imports another.
