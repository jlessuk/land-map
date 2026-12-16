# US Public Lands at Risk

An interactive 3D map of threats to America's public land (sales, transfers, mining and drilling leases, monument cuts, rule rollbacks, and the lawsuits fighting them) for people who hike, hunt, camp, ranch or live near it.

**Status:** early, under active development · **Live prototype:** https://land-map-6cd.pages.dev · **License:** MIT

**Works today:** 3D satellite map of every PAD-US unit (all states but AZ, IA, NH, WI) · agency filter · search over 8,497 federal units · fly-to on click · 10 human-reviewed threat stories in a news panel · review queue for incoming stories.
**Not yet:** threatened units aren't highlighted on the map. Both data pipelines work but are switched off.

## Goals

| Tier | Goal |
|---|---|
| **Now** | Highlight threatened units on the map, with a visual style per threat type |
| | Import tool: validate, dedupe and unit-match batches of researched stories |
| | Small units visible at national zoom (clustered pins or minimum-size markers) |
| | All 50 states: fill the four tile gaps and write unit descriptions beyond Wyoming |
| | Mobile layout, and an embeddable map for newsrooms and advocacy groups |
| **Next** | Track every way a threat arrives: Federal Register, BLM lease sales, NEPA comment periods, mining claims, court dockets |
| | Bring back the legislative layer, with LLM-assisted bill-to-land matching that a person approves |
| | Comment-period tracker with deadlines and a direct link to comment |
| | "Watch this land": alerts when a place you care about gets a new threat |
| | Who to contact: congressional districts that overlap each unit |
| | Land-use layers: grazing allotments, oil and gas leases, mining claims, timber sales, fire perimeters |
| **Moonshots** | Diff each annual PAD-US release to detect boundary cuts and land disposals automatically |
| | Satellite change detection (Sentinel-2 / Landsat) for new roads, well pads and mines |
| | A time slider for every unit: boundaries, protections and threats across decades |
| | A threat score per unit, combining legislation, litigation, leasing and news |
| | An open API and dataset of threats to US public land |
| | State trust lands, which are sold off far more often than federal land |

## Technical highlights

| Component | How it works | Why it's interesting |
|---|---|---|
| **National vector tiles** | 652,827 PAD-US units (about 3 GB of GeoJSON) go from state FileGDBs through GDAL/geopandas and tippecanoe (zoom 4–14) into one PMTiles archive on Cloudflare R2 | The browser reads tiles with HTTP range requests. No tile server, $0 hosting |
| **3D terrain** | USGS imagery over AWS Terrain Tiles (Terrarium elevation). `maplibre-contour` builds contour lines in the browser | Satellite, terrain and contours from open data with no API keys. The camera tilts as you zoom in |
| **Hover and selection** | MapLibre feature-state with `promoteId` | Replaced per-hover restyling, which re-rendered every tile on every mouse move |
| **Search** | Prebuilt 1 MB name index, loaded once | Instant search with no backend |
| **Story backend** | Cloudflare Worker + D1 (SQLite): public story API, plus a review queue (pending, then approve or reject, deduped by URL) | Serverless and free. Stories don't trigger site rebuilds |
| **Large uploads** | Worker-proxied R2 multipart upload | Gets gigabyte-scale tile archives past the 100 MB request limit |
| **News discovery** *(off)* | GDELT + Google News on GitHub Actions, filtered to mainstream outlets *after* the query | Google's `site:` operator silently drops the other search terms. GDELT's per-IP rate limit is shared on cloud runners, so it's best-effort |
| **Legislation** *(paused)* | Congress.gov API, then full bill XML, then exact and normalized name matching to PAD-US units, PLSS legal-description flags, and a 1–5 risk score by how far the bill has moved | BLM checkerboard parcels are merged into readable outlines by buffering 1,700 m out and 1,200 m back in |

**Key decisions** (full log in [docs/OPERATIONS.md](docs/OPERATIONS.md)):
- **A person confirms every story-to-land match.** Sources give a title and URL only, and paywalls and bot blocking make scraping unreliable.
- **Stories moved from git-committed JSON to D1,** because every new story was forcing a site rebuild.
- **The legislation pipeline is paused** because bill-to-unit matching was too noisy for its value.
- **Discovery runs on GitHub Actions, not in the Worker,** because a slow, rate-limited batch job doesn't fit a request-scoped Worker.

```
Research (AI-assisted) ─┐               GitHub Actions: fetch_news.py → generate_stories.py
                        ▼                                       │
          review.html ◄── /pending ── Cloudflare Worker /ingest ◄┘
                        │ /approve
                        ▼
  Worker + D1 ── GET /stories ──┐
  R2 PMTiles (range requests) ──┼──► Map: Vite + MapLibre GL on Cloudflare Pages
  USGS imagery · AWS terrain ───┘
```

**Stack:** MapLibre GL JS · PMTiles · Vite · vanilla JS · Cloudflare Pages, Workers, D1, R2 · Python (geopandas, pyogrio, GDAL) · tippecanoe · GitHub Actions
**Built with:** AI coding agents (Claude Code). I make the decisions, and the log above records the reasoning.

## Run it

`npm install && npm run dev` serves the map at http://localhost:5173, with tiles streamed from R2. `npm test` runs the tests. Runbooks are in [docs/OPERATIONS.md](docs/OPERATIONS.md), the file map is [docs/CODEMAP.md](docs/CODEMAP.md), and diagrams are in [docs/architecture.html](docs/architecture.html).
