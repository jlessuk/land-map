# Build Progress

This file tracks the build plan. Checked items are complete.

---

## Prerequisite — Data Cleanup
- [x] Mark bad/protective entries in `reviewed-matches.json` with `"exclude": true` + `"exclude_reason"`
- [x] Keep excluded entries for audit trail — pipeline skips them
- [x] 87 of 97 entries excluded; 10 genuine threats remain

## Step 1 — Default Visibility
- [x] `DEFAULT_HIDDEN` in `state.js` hides: state, local, other, dod, othf, usbr
- [x] Tribal (TRIB) visible by default

## Step 2 — Threat Type System
- [x] `threat_type` field added to all entries in `reviewed-matches.json` (auto-inferred from bill title)
- [x] Taxonomy: `sale-transfer`, `rmp-revision`, `extraction`, `administrative`, `protective`
- [x] `generate_at_risk.py` carries `threat_type` through to `at-risk.geojson`
- [ ] Manual review pass to verify/correct auto-inferred types (deferred)

## Step 3 — Regenerate at-risk.geojson
- [x] `generate_at_risk.py` updated: skips `exclude:true`, adds `threat_type`, fixes `rows` NameError
- [x] `at-risk.geojson` regenerated: 8 genuine-threat features, all with `threat_type` populated
- [x] Built from full national PAD-US (652,827 features)

## Step 4 — At-Risk List Panel
- [x] `src/risk-list.js`: loads `at-risk.geojson`, renders sorted list, click → fly + info panel
- [x] `index.html`: `#risk-list-panel` + `#risk-list-toggle` button
- [x] `src/style.css`: panel, toggle button, level headers, row styles
- [x] `src/map.js`: exports `getMap()` so risk-list can call `fitBounds`
- [x] `src/app.js`: `initRiskList(map)` called after map `load` event
- [ ] Verify panel renders correctly in browser

## Step 5 — Enhanced Info Panel
- [x] `src/congress.js`: `THREAT_LABELS`, `THREAT_COLORS`, `billWebUrl()`, `stateRepUrl()`, `formatActionDate()`
- [x] `src/ui.js`: threat-type badge, last-action date, Congress.gov link, state rep link
- [x] `index.html`: new DOM elements in `#info-panel-risk` (badge, date, links)
- [x] `src/style.css`: `.risk-box-*` styles, `.threat-badge`
- [ ] Verify all links render correctly in browser
- [ ] Add `summary` field to high-risk entries in `reviewed-matches.json` (optional, deferred)

## Step 6 — Rep Lookup
- [x] Static `STATE_ABBR` map (50 states + DC) in `src/congress.js`
- [x] `stateRepUrl(stateName)` → congress.gov 119th Congress member search URL
- [x] Rendered as "Contact your senators ↗" link in info panel

## Step 7 — Pipeline Automation
- [ ] `.github/workflows/daily-pipeline.yml`: daily cron → fetch → match → classify
- [ ] Flag net-new pending matches (do NOT auto-update `reviewed-matches.json`)
- [ ] Open GitHub Issue or draft PR for human review

---

## Infrastructure (complete)

### National PMTiles
- [x] `pad-us-national.geojson` built from all 50-state GDB zips (652,827 features)
  - Missing states: AZ, IA, NH, WI — skipped gracefully
  - Antimeridian crossers filtered in `BAD_GEOMETRY_UNITS` (map.js)
- [x] `pad-us-national.pmtiles` (1.19 GB) uploaded to Cloudflare R2
- [x] Map tile URL updated to national PMTiles

### Rendering
- [x] Diagonal hatch patterns for at-risk fills (canvas-generated, 126 combinations)
- [x] Dual-zoom morphing: blob hatches (z4–8) → exact parcel hatches (z8+)
- [x] `fill-sort-key: -GIS_Acres` so smaller parcels render above larger neighbors
- [x] Selection outline color matches risk level

### Pipeline Scripts
- [x] `fetch_bills.py` — Congress.gov API fetcher
- [x] `match_bills.py` — PAD-US name matcher (exact + fuzzy)
- [x] `classify_risk.py` — risk level 1–5 from latest_action text
- [x] `auto_accept.py` — auto-accept exact matches
- [x] `generate_at_risk.py` — dissolves PAD-US geometry, writes at-risk.geojson
- [x] `upload_to_r2.py` — multipart upload to Cloudflare R2
- [x] `run_all.bat` — runs full local pipeline
