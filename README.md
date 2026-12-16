# US Public Lands at Risk

An interactive 3D map of threats to America's public land: land sales and transfers, mining and drilling leases, monument cuts, rule rollbacks, and the lawsuits fighting them. It's for anyone who hikes, hunts, camps, ranches or lives near federal land and wants to know what's happening to it and who to call.

**Status: early, under active development.** Live prototype: https://land-map-6cd.pages.dev

## Goals

### Now
- **3D terrain map:** satellite imagery, terrain, contour lines, fly-to on click, and floating unit labels (in progress on `topo-terrain`)
- **Research import tool:** validate, dedupe and match batches of researched stories to PAD-US units, then send them to review
- **Small units at national zoom:** clustered pins or minimum-size markers, so a 40-acre monument isn't invisible next to a 2-million-acre forest
- **All 50 states:** fill in the four states missing from the national tiles (AZ, IA, NH, WI) and write unit descriptions beyond Wyoming
- **Mobile layout,** plus an embeddable map for newsrooms and advocacy groups

### Next
- **Track every way a threat arrives:** Federal Register notices, BLM lease sales, NEPA documents and comment periods, mining claims, and federal court dockets, alongside the news
- **Bring back the legislative layer** with better bill-to-land matching: name matching, PLSS legal descriptions and an LLM reading the full bill text, with a person approving each match
- **Comment-period tracker:** open public comment periods with deadlines and a direct link to comment
- **"Watch this land":** alerts when a place you care about gets a new story, lease sale or rule change
- **Who to contact:** congressional districts that overlap each unit, with their representatives
- **Land-use layers:** grazing allotments, oil and gas leases, mining claims, timber sales, wildfire perimeters

### Moonshots
- **Automatic boundary-change detection:** diff each annual PAD-US release to catch monument cuts, transfers and disposals as soon as the data shows them
- **Satellite change detection** (Sentinel-2 / Landsat) to flag new roads, well pads and mines on public land
- **A time slider for every unit:** its boundaries, protections and threats across decades
- **A threat score for every unit,** combining legislation, litigation, leasing and news signals
- **An open API and dataset** of threats to US public land for journalists and researchers
- **State trust lands,** which are sold off far more often than federal land

## Technical highlights

**National vector tiles with no tile server.** The whole USGS protected-areas database (PAD-US: 652,827 units, about 3 GB of GeoJSON) is converted from per-state FileGDBs with GDAL and geopandas, tiled with tippecanoe (zoom 4–14), and packed into one PMTiles archive on Cloudflare R2. The browser reads tiles straight out of that archive with HTTP range requests, so there's nothing to run and hosting is free.

**3D terrain from open data, built in the browser.** MapLibre GL draws USGS satellite imagery on top of AWS Terrain Tiles (Terrarium-encoded elevation). Contour lines are generated client-side from the same elevation tiles with `maplibre-contour`. A paper-toned topo mode adds hillshading from that data too. The camera tilts as you zoom in, and clicking a unit flies to an angled view with a label anchored to the terrain.

**Fast interaction across 650k features.** Hover and selection use MapLibre feature-state (`promoteId`) instead of restyling layers. The old approach re-rendered every tile on every mouse move. Search runs over a prebuilt 1 MB name index, so it needs no backend.

**Serverless backend on free tiers.** A Cloudflare Worker plus D1 (SQLite at the edge) serves the story API and a review queue: ingest, then pending, then approve or reject, with duplicates dropped by URL. The same Worker handles multipart uploads to R2, so multi-gigabyte tile archives get through the 100 MB request limit. The whole stack costs $0 a month.

**Two Python data pipelines:**
- **News discovery** (parked): queries GDELT and Google News and filters to mainstream outlets *after* the query, because Google's `site:` operator silently drops the other search terms. GDELT is treated as best-effort: its one-request-per-5-seconds limit is per IP and shared with everyone else on a cloud runner, so when it's rate-limited the run carries on with Google News. Runs on GitHub Actions.
- **Legislation** (paused): pulls bills from the Congress.gov API and fetches the full bill XML. It matches bill text to PAD-US units by exact and normalized name, flags bills that contain PLSS legal descriptions (`T. 27 N., R. 78 W.`), and scores each bill's risk from 1 to 5 by how far it has moved. Only exact-name matches are accepted automatically, into a curated matches file that's edited by hand. BLM "checkerboard" parcels are merged into readable outlines by buffering each unit out 1,700 m and back in 1,200 m.

**Human in the loop, on purpose.** News sources usually return only a title and a URL, and paywalls, bot blocking and JS-rendered pages make scraping unreliable. So a person confirms every story-to-land match. Research done in AI-assisted research sessions arrives as structured data and goes through the same review queue.

```
AI-assisted research ─┐                    GitHub Actions (news discovery)
                      ▼                                │ fetch_news.py → generate_stories.py
          import / review.html  ◄── /pending ── Worker /ingest (status = pending)
                      │ /approve/<id>
                      ▼
  Cloudflare Worker + D1 ── GET /stories (public, approved only) ──┐
                                                                   ▼
  R2: pad-us-national.pmtiles (z4–14, range requests) ──► Map (Vite + MapLibre GL, Cloudflare Pages)
  OpenFreeMap (roads, labels) · USGS imagery · AWS Terrain Tiles → terrain, hillshade, contours ──►
```

**Stack:** MapLibre GL JS · PMTiles · Vite · vanilla JS modules · Cloudflare Pages, Workers, D1, R2 · Python (geopandas, pyogrio, GDAL) · tippecanoe · GitHub Actions

## Run it

```
npm install
npm run dev    # http://localhost:5173
```

Tiles stream from R2, so there's nothing to download first. Status, runbooks and design decisions are in [docs/OPERATIONS.md](docs/OPERATIONS.md). The file map is [docs/CODEMAP.md](docs/CODEMAP.md), and the diagrams are in [docs/architecture.html](docs/architecture.html).
