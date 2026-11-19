# US Public Lands at Risk

News + threat tracker for US federal land: open the map, see what's happening to land you use, know who to contact.

- **Live:** https://land-map-6cd.pages.dev (Cloudflare Pages, builds `master`)
- **Agent rules:** `CLAUDE.md` · **File map:** `docs/CODEMAP.md` · **Diagrams:** `docs/architecture.html` · **Research brief:** `COWORK-BRIEF.md`

## Status (as of 2026-11-19)
| Area | Label | Notes |
|---|---|---|
| Map view mode | ACTIVE | **Currently all units** (`SHOW_ALL_UNITS = true` in `src/state.js`, 2026-11-19): news set aside while the map viewing experience is built out. `false` = endangered-only view (only units with an approved story). Old full map without terrain: git tag `all-units-v1`. |
| Satellite + 3D terrain style | ACTIVE (branch `topo-terrain`) | USGS National Map imagery (public domain, no key, US only) under OpenFreeMap roads/labels; `SATELLITE_ENABLED = false` in `src/state.js` switches to the paper-toned topo basemap with hillshade. Contour lines (ft), 3D terrain, agency-colored halo + edge borders. Terrain exaggeration 2x (`TERRAIN_EXAGGERATION`), tilt 60° (max 75° by hand). Clicking a unit or a search result flies to it, always landing at tilt zoom (≥ 9) and tilted; click-zoom never zooms out. Contrast: imagery muted (saturation −0.35, brightness max 0.78); every unit edge has a dark casing under a bright agency-colored line; PAD-US `Category = Designation` (wilderness, roadless…) drawn as faint dashed lines with no fill (hatch removed); glow only on hovered/selected unit; contours show index lines only below zoom 12. Selecting a unit (click or search) gives a white edge + glow and a floating label card on a stem above it (HTML marker on the terrain; removed when the panel closes). Hover highlights only the unit under the cursor (white edge, stronger tint) via feature-state (`promoteId: Unit_Nm`); the old agency-wide hover dimming was removed because it re-tiled every feature on each hover. Flat at national zoom, tilts to 55° past zoom 9, flattens below zoom 7. Elevation: AWS Terrain Tiles (free, no key) via `maplibre-contour`. `TERRAIN_ENABLED = false` in `src/state.js` returns to flat 2D. |
| Story data (D1 via Worker) | ACTIVE | 10 approved stories. Stories enter via Cowork research → import → approve. |
| Review page `/review.html` | ACTIVE | Approve/reject pending stories; key = `UPLOAD_SECRET`. |
| News discovery pipeline | PARKED | `fetch_news.py` → `generate_stories.py` → `/ingest`. GitHub Actions workflow is manual-only (cron commented out). |
| Story pins/clusters (`src/news.js`) | DORMANT | Not imported by `app.js`. |
| Legislative risk layer | FROZEN | `RISK_LAYER_ENABLED = false`. Do not touch. |
| Land-use data | NOT STARTED | Deferred until news layer is stable. |

**Branches:** `topo-terrain` = map styling prototype, branched from `endangered-only`, local only. `endangered-only` = this work, pushed, PR to `master` pending local preview. `master` = live, old version (all units, stories read from git JSON). Merge conflicts on `public/data/stories*.json` → resolve by deleting those files.

## Live stories (D1, approved)
| Unit | Agency | Date | Issue |
|---|---|---|---|
| Yosemite National Park | NPS | 2026-08-28 | Reported land swap of a park strip to a private developer |
| Bears Ears National Monument | BLM | 2026-10-16 | Judge revives lawsuits over 2026 monument cuts |
| Big Bend National Park | NPS | 2026-11-09 | Supreme Court lets border construction resume |
| Chaco Culture National Historical Park | NPS | 2026-07-29 | BLM moves to lift 20-year mining/leasing ban |
| Izembek National Wildlife Refuge | FWS | 2026-08-20 | Judge voids land trade behind King Cove road |
| Arctic National Wildlife Refuge | FWS | 2026-11-06 | AIDEA seismic exploration paused to mid-Jan 2027 |
| Shoshone National Forest | USFS | 2026-08-21 | Roadless Rule repeal proposal |
| Black Hills National Forest | USFS | 2026-08-24 | Fast-tracked Bear Lodge rare earth mine |
| Organ Pipe Cactus National Monument | NPS | 2026-09-11 | Border wall on Tohono O'odham land / Quitobaquito |
| Superior National Forest | USFS | 2026-04-18 | Senate vote lifting Boundary Waters mining ban |

## Architecture
```
Cowork research ─┐                       (PARKED) GitHub Actions / run_news.bat
                 ▼                                   │ fetch_news.py → generate_stories.py
        import / review.html  ◄── /pending ── Worker /ingest (status=pending)
                 │ /approve/<id>
                 ▼
  Worker `land-map-upload` + D1 `land-map-stories` ── GET /stories (public, approved only)
                                                             │
  R2 `land-map-data`: pad-us-national.pmtiles (z4–14) ──► Map (Vite + MapLibre, Pages)
  OpenFreeMap basemap (roads, labels) ───────────────────►
  USGS National Map imagery (satellite) ─────────────────►
  AWS Terrain Tiles (DEM) → maplibre-contour → terrain, hillshade, contours ►
```

## Files
| Path | Label | Purpose |
|---|---|---|
| `index.html` | ACTIVE | Map page markup |
| `review.html` | ACTIVE | Review page entry (no map libs) |
| `vite.config.js` | ACTIVE | Builds both pages |
| `src/app.js` | ACTIVE | Entry: loadData → UI → news panel → map → search |
| `src/state.js` | ACTIVE | Shared state + flags `SHOW_ALL_UNITS`, `TERRAIN_ENABLED`, `SATELLITE_ENABLED`, `RISK_LAYER_ENABLED` |
| `src/data.js` | ACTIVE | Fetches `units-wy.json` + `/stories`; agency colors/labels |
| `src/map.js` | ACTIVE | MapLibre + PMTiles layers, satellite/terrain/hillshade/contours, auto-tilt, click-to-zoom, visibility filter, hover/click |
| `src/ui.js` | ACTIVE | Info panel, legend, tooltip (contains FROZEN flag branches) |
| `src/search.js` | ACTIVE | Unit search over `search-index.json` |
| `src/news-panel.js` | ACTIVE | "In the News" feed panel |
| `src/style.css` | ACTIVE | Map page styles |
| `src/review.js`, `src/review.css` | ACTIVE | Review queue UI |
| `src/news.js` | DORMANT | Story pin/cluster layer |
| `src/risk-list.js`, `src/congress.js` | FROZEN | At-risk panel, bill links |
| `public/data/search-index.json` | ACTIVE | Unit list {n,a,b,s,t} for search + review picker (written by `generate_stories.py`) |
| `public/data/units-wy.json` | ACTIVE | Unit descriptions, Wyoming only |
| `public/data/at-risk.geojson` | FROZEN | At-risk outlines |
| `worker/index.js` | ACTIVE | Story API + R2 multipart upload routes |
| `worker/schema.sql` | ACTIVE | D1 `stories` table |
| `worker/wrangler.toml.example` | ACTIVE | Template; real `wrangler.toml` is gitignored |
| `scripts/fetch_news.py`, `scripts/generate_stories.py`, `run_news.bat` | PARKED | Discovery pipeline |
| `.github/workflows/news-pipeline.yml` | PARKED | Manual-dispatch runner for the above |
| `scripts/fetch_bills.py`, `match_bills.py`, `classify_risk.py`, `auto_accept.py`, `generate_at_risk.py`, `run_legislative.bat` | FROZEN | Legislative pipeline |
| `scripts/gdb_to_geojson.py`, `build_national_geojson.py`, `build_name_index.py`, `upload_to_r2.py` | ONE-TIME | Tile/index rebuild + R2 upload |
| `data/` | local | Gitignored staging (3 GB national GeoJSON, raw fetch output) |
| `.scratch/` | local | Gitignored throwaway scripts (`approve.py` = how the first 10 stories were approved) |

## Runbooks
**Dev:** `npm run dev` → http://localhost:5173 (map), http://localhost:5173/review.html (review; key = `UPLOAD_SECRET`). Tiles stream from R2.

**Setup:** `.env` at root: `UPLOAD_SECRET=…`, `CONGRESS_API_KEY=…` (FROZEN pipeline only). Python venv: `python -m venv scripts/venv` then `scripts\venv\Scripts\pip install geopandas pyogrio requests feedparser sgmllib3k`.

**Worker API** (`https://land-map-upload.jonahdaxlessuk.workers.dev`, all routes except `GET /stories` need `Authorization: Bearer <UPLOAD_SECRET>`):
| Route | Purpose |
|---|---|
| `POST /ingest` | body `[{url, headline, source, date, query}]` → pending (dedup by URL) |
| `GET /stories` | approved stories (public) |
| `GET /pending` | review queue |
| `POST /approve/<id>` | body `{unit_name, agency, state_nm, total_acres, bounds, summary, tags}`; unit fields come from `search-index.json` entry `{n,a,s,t,b}` |
| `POST /reject/<id>` | reject (re-ingesting the URL stays a no-op) |
| `/init`, `/part`, `/complete` | R2 multipart upload (used by `upload_to_r2.py`) |

**D1 schema:** `npx wrangler d1 execute land-map-stories --file=worker/schema.sql --remote` (run from repo root; needs `worker/wrangler.toml`).

**Tags:** kebab-case, from `COWORK-BRIEF.md` vocabulary (e.g. `monument-reduction`, `leasing`, `legal-action`). `src/state.js RISK_TAGS` (`sale-risk`, `budget-cut`) mark risk styling; the review page's checkbox list (`TAG_OPTIONS` in `src/review.js`) differs — known mismatch.

**Parked discovery pipeline:** `run_news.bat`, or `fetch_news.py --days 3` then `generate_stories.py` (needs `UPLOAD_SECRET`). Writes candidates as pending + rewrites `search-index.json` (commit it if changed). Workflow needs repo secret `UPLOAD_SECRET` and `unit-name-index.json` on R2.

**Frozen legislative pipeline:** `run_legislative.bat` (fetch_bills → match_bills → classify_risk → auto_accept → generate_at_risk). Output `public/data/at-risk.geojson`. Curated truth: `data/reviewed-matches.json` (`"exclude": true` skips an entry).

**Rebuild PAD-US tiles (≈ yearly, WSL):** download state GDB zips (https://www.sciencebase.gov/catalog/item/6759abcfd34edfeb8710a004) → `gdb_to_geojson.py data/<STATE>.zip data/pad-us-<st>.geojson` → `build_national_geojson.py` → `build_name_index.py data/pad-us-national.geojson data/unit-name-index.json` → `tippecanoe -o /tmp/pad-us-national.mbtiles -z14 -Z4 -l padus --drop-densest-as-needed data/pad-us-national.geojson` → `pmtiles convert /tmp/pad-us-national.mbtiles /tmp/pad-us-national.pmtiles` → `upload_to_r2.py /tmp/pad-us-national.pmtiles pad-us-national.pmtiles`. Gaps: AZ, IA, NH, WI zips missing. Antimeridian-crossing units are excluded in `src/map.js BAD_GEOMETRY_UNITS` (Papahanaumokuakea, Alaska Maritime NWR, Aleutian Islands WA).

## Decisions (why things are the way they are)
- Stories in D1, not git (2026-08-09): git-committed JSON forced a Pages rebuild per story; old cron also silently failed 3 months on a missing R2 file.
- No automated unit matching or scraping: sources return title/url only; paywalls (e.g. HCN), cloud-IP bot blocking, and JS-rendered pages make scraping unreliable. A human reads and matches.
- Discovery filters by mainstream source, post-query (2026-08-13): Google News `site:` silently drops other terms when combined; GDELT's 5 s/IP rate limit fails from shared cloud IPs. Query on topic, filter outlets in Python.
- Discovery is Python on GitHub Actions, not a Worker: GDELT rate limits need retry/backoff outside a request-scoped Worker.
- Legislative pipeline frozen: bill text → unit matching was too noisy for the value.
- Endangered-only default (2026-11-12): the product is threatened land, not a full land map. All-units mode kept behind `SHOW_ALL_UNITS` + tag `all-units-v1`.
- Daily cron off (2026-11-12): stories come in waves; research moved to Cowork.

## Frozen legislative tracking (reference, as of 2026-05-06)
| Unit | Agency | Level | Bill / Law |
|---|---|---|---|
| Arctic NWR | FWS | 5 Active | HJRES-131 / PL 119-52 — Coastal Plain leasing restored |
| Superior NF | USFS | 5 Active | HJRES-140 / PL 119-85 — Boundary Waters withdrawal reversed |
| Central Yukon FO | BLM | 5 Active | HJRES-106 / PL 119-50 — RMP nullified |
| Buffalo FO | BLM | 5 Active | HJRES-130 / PL 119-51 — RMP rollback |
| Miles City FO | BLM | 5 Active | HJRES-104 / PL 119-48 — RMP rollback |
| North Dakota FO | BLM | 5 Active | HJRES-105 / PL 119-49 — RMP rollback |
| Yosemite NP | NPS | 2 Elevated | HR-4041 — forest management exemptions |
| Harpers Ferry NHP | NPS | 1 Watch | S-2280 — land transfer |
| Talladega NF, Capitol Reef NP, Gateway NRA, Gateway Arch NP | — | 1 Watch | bills pending |

Levels: 1 introduced · 2 passed committee · 3 passed one chamber · 4 enrolled · 5 enacted.

## Roadmap
**Done:** PAD-US national base map (652,827 units, z4–14) · legislative pipeline (frozen) · news pin layer (dormant) · info panel · D1 story architecture (2026-08-09) · review page · source-filtered discovery (2026-08-13) · endangered-only view + `SHOW_ALL_UNITS` + tag `all-units-v1` (2026-11-12) · first 10 reviewed stories (2026-11-12) · repo hygiene: status labels, `worker/` rename, `run_legislative.bat` rename, agent-oriented docs (2026-11-18).

**Next (presentation focus):**
- [ ] Merge `endangered-only` → `master` after local preview
- [ ] `scripts/import_cowork.py`: validate + dedupe + approve a Cowork batch
- [ ] Map aesthetics: satellite + 3D terrain + contours + click-to-zoom on `topo-terrain` (2026-11-19) — review on localhost, then merge
- [ ] Small units visible at national zoom (pins or min-size markers)
- [ ] Unit descriptions beyond Wyoming
- [ ] Mobile layout · embed code

**Later:** `npm audit` shows 6 pre-existing advisories (maplibre-gl ≤6.4 critical; vite/esbuild/postcss; pmtiles→fflate) — fixing maplibre-gl means a major upgrade to v6 · edge-cache `/stories` · protect review page (Cloudflare Access) · `vite build` check on PRs · isolate FROZEN flag branches if ever unfrozen.

## Infrastructure
| Service | Use | Free tier |
|---|---|---|
| Cloudflare Pages | frontend | 500 builds/mo |
| Cloudflare R2 `land-map-data` | PMTiles, indexes (public: `https://pub-bdc2c7b1ac9a4433b370860680b9321f.r2.dev/`) | 10 GB, 10M reads/mo |
| Cloudflare D1 `land-map-stories` | stories + review queue | 5 GB, 5M rows read/day |
| Cloudflare Worker `land-map-upload` | story API, R2 uploads | free plan |
| GitHub Actions | parked discovery runner | free (public repo) |
| OpenFreeMap | basemap tiles (roads, labels) | free, no key |
| USGS National Map `USGSImageryOnly` | satellite imagery | public domain, no key, US only |
| AWS Terrain Tiles (`elevation-tiles-prod`, terrarium) | elevation for terrain, hillshade, contours | free open data, no key |
| Congress.gov API | FROZEN pipeline | free key |
