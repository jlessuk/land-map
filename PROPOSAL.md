# US Public Lands Advocacy Map — Project Proposal & Roadmap

**Last updated:** 2026-05-05  
**Status:** Phase 1 near-complete (Wyoming base map)

---

## Vision

A free, embeddable, continuously-updated web map that shows:

1. **Who manages every acre of US public land** (the base layer — already built)
2. **Which of those lands are under legislative threat and at what urgency level** (the "at-risk" border layer)
3. **Where active news coverage is focused** (the news pin layer)

The core innovation is an automated pipeline that reads real legislation from Congress.gov, extracts the specific land units named in each bill, matches them against the PAD-US polygon database, and renders a calibrated threat level on the map — updated daily, at zero cost, without manual data entry for the majority of cases.

The goal is to make the abstract ("Congress is debating federal land sales") visually concrete and geographically specific ("this exact forest you've hiked is on the table"). That specificity is what drives advocacy.

---

## What's Been Built (Phase 1)

### Data pipeline
- `scripts/gdb_to_geojson.py` — Converts PAD-US state GDB zip → GeoJSON using pyogrio
- Python venv at `scripts/venv/` with pyogrio + geopandas (bundles GDAL, no system install needed)
- Tippecanoe (WSL) + PMTiles CLI for GeoJSON → MBTiles → PMTiles conversion
- Wyoming PMTiles: `data/pad-us-wy.pmtiles` — 29.7 MB, zoom 4–14, vector layer "padus", 6 fields

### Frontend (`public/index.html`)
- MapLibre GL JS v5.24.0 (SRI-hashed CDN)
- PMTiles JS v4.4.1 (SRI-hashed CDN)
- OpenFreeMap base tiles (free, no API key)
- Agency color-coded fill layer keyed to `Mang_Name` field
- Outline layer
- Legend panel with per-agency checkboxes + Select/Deselect All toggle
- Hover highlighting: hovered agency type brightens statewide, everything else dims
- Legend row highlights to match hovered agency

### PAD-US fields available per feature
| Field | Example value |
|---|---|
| `Unit_Nm` | "Bridger-Teton National Forest" |
| `Mang_Name` | "USFS" |
| `Mang_Type` | "FED" |
| `GIS_Acres` | 3,440,232 |
| `State_Nm` | "Wyoming" |
| `Category` | "Fee" |

### Infrastructure
- Git repo: `github.com/jlessuk/land-map` (public — required for free GitHub Actions)
- Cloudflare Pages + R2 (not yet deployed — pending Phase 1 completion)
- `.gitignore` excludes all large data files (geojson, mbtiles, pmtiles, zip)

### Remaining Phase 1 steps
- [ ] Hover tooltip (unit name + agency on hover)
- [ ] Click panel (unit name, agency, acreage — foundation for news sidebar)
- [ ] Production deploy to Cloudflare Pages
- [ ] Upload PMTiles to Cloudflare R2, update map URL

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                        MAP LAYERS                           │
│                                                             │
│  [Base]  OpenFreeMap tiles (roads, terrain, labels)         │
│  [Fill]  PAD-US polygons, colored by managing agency        │
│  [Risk]  At-risk borders, styled by threat level  ← Phase 2 │
│  [News]  Story pins (dots), clickable             ← Phase 3 │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│                      DATA SOURCES                           │
│                                                             │
│  PAD-US (USGS)          → base polygons (static, ~annual)  │
│  BLM NLCS               → disposal designations (baseline) │
│  BLM ePlanning          → active admin actions (weekly)    │
│  Congress.gov API       → legislation (daily)              │
│  Curated GeoJSON        → manual overrides (as needed)     │
│  RSS feeds              → news stories (daily)             │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│                   AUTOMATION (GitHub Actions)               │
│                                                             │
│  Daily cron → fetch bills → extract names → match polygons  │
│             → assign risk levels → write at-risk.geojson   │
│             → fetch RSS → tag stories → write stories.json  │
│             → upload both to Cloudflare R2                  │
└─────────────────────────────────────────────────────────────┘
```

---

## The Legislation Intelligence Pipeline

This is the novel core of the project. The goal: go from "a bill was introduced in Congress" to "these specific polygons on the map are now highlighted as threatened," automatically, without manual data entry.

### Why this is feasible

Congressional bills that affect specific federal lands are formal legal documents. They reference lands by their **official administrative names** — the same names that exist in the `Unit_Nm` field of PAD-US. "Bears Ears National Monument," "Bridger-Teton National Forest," "Thunder Basin National Grassland" — these aren't casual references, they're legally precise. That precision is what makes automated matching possible.

### The matching confidence tiers

| Reference type in bill | Matchability | Example |
|---|---|---|
| Named monument / forest / refuge | High (~90%) | "Bears Ears National Monument" |
| Named BLM unit | High | "Pinedale Anticline Project Area" |
| PLSS legal description | Medium (requires PLSS dataset join) | "T.12N., R.5W., Section 24, Wyoming" |
| BLM field office jurisdiction | Medium | "lands managed by the Rawlins Field Office" |
| Vague acreage + county | Low | "approx. 50,000 acres in Carbon County" |
| Internal/leaked list (no legislation) | Manual only | — |

High-confidence matches handle the bulk of high-profile, advocacy-relevant parcels. Lower-confidence cases fall back to the manual curated file.

### Pipeline components

#### 1. PAD-US Unit Name Index
A script runs once (and re-runs whenever PAD-US data updates) to extract every unique `Unit_Nm` and map it to the corresponding feature IDs in the PMTiles source. Output: `data/unit-name-index.json`.

```json
{
  "Bridger-Teton National Forest": { "ids": [4821, 4822, ...], "agency": "USFS", "acres": 3440232 },
  "Thunder Basin National Grassland": { "ids": [1143], "agency": "USFS", "acres": 572000 },
  ...
}
```

This index is the lookup table that makes all downstream matching possible. It's the foundational piece.

#### 2. Congress.gov API Fetcher
Daily GitHub Actions job queries the Congress.gov API for bills updated in the last 24 hours matching keywords:
- `"federal land"`, `"public land"`, `"national monument"`, `"national forest"`
- `"disposal"`, `"transfer"`, `"sale"`, `"conveyance"`
- `"wilderness"`, `"wildlife refuge"`, `"Bureau of Land Management"`

API is free, no auth required for basic access (API key available for higher rate limits, stored as GitHub Actions secret).

Returns: bill number, title, sponsor, status, full text URL, last action date.

#### 3. Bill Text Extractor
For each bill flagged by the fetcher, downloads and parses the full bill text. Runs the unit name index as a lookup against the text:

- **Exact match**: bill text contains "Bridger-Teton National Forest" → direct hit
- **Fuzzy match**: bill text contains "Bridger Teton National Forest" (no hyphen) → flagged for review, high confidence
- **Partial match**: bill text contains "Teton" → flagged for review, low confidence, needs manual confirm

Outputs a list of `(bill_id, unit_name, confidence, match_type)` tuples.

**PLSS handling (Phase 2c extension):** A separate module joins against the BLM PLSS dataset for township/range/section descriptions. Outputs approximate bounding polygons for PLSS-described parcels.

#### 4. Risk Level Classifier
Maps bill status → risk level (integer 1–5):

| Level | Label | Bill status | Visual treatment |
|---|---|---|---|
| 1 | Watch | Introduced | Thin dashed outline, muted amber |
| 2 | Elevated | Passed committee | Solid thin outline, amber |
| 3 | High | Passed one chamber | Solid medium outline, orange |
| 4 | Critical | Enrolled (both chambers) | Solid bold outline, red-orange |
| 5 | Active | Enacted / signed | Bold solid outline, red |
| — | Administrative | BLM ePlanning active | Dotted outline, gray-blue |
| — | Baseline | NLCS disposal-designated | Very thin dotted, gray |

Risk level also factors in: bill has companion bill in other chamber (escalates by 0.5), bill has committee hearing scheduled (escalates), bill is attached as rider to must-pass legislation (escalates to 3 minimum).

#### 5. at-risk.geojson Generator
Takes matched unit names + risk levels, looks up their polygon geometries from PAD-US, and writes `data/at-risk.geojson`:

```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "geometry": { ... },
      "properties": {
        "unit_nm": "Bears Ears National Monument",
        "risk_level": 3,
        "risk_label": "High",
        "bill_id": "HR-1234",
        "bill_title": "Federal Land Disposal Act of 2026",
        "bill_status": "Passed House",
        "last_updated": "2026-05-05",
        "source": "congress",
        "confidence": "high",
        "nlcs_disposal": false,
        "eplanning_active": true
      }
    }
  ]
}
```

#### 6. Human Review Gate
Before any geojson is published to R2 and rendered on the live map, it passes through a lightweight review step:
- Auto-generated `pending-review.json` is committed to the repo
- A simple review script (`scripts/review_at_risk.py`) displays each pending match with context and prompts accept/reject/edit
- Accepted matches move to `at-risk.geojson`, rejected ones are logged to `false-positives.json` (used to improve future matching)
- Initially manual; can be partially automated as confidence in the matcher grows

#### 7. Manual Curation Escape Hatch
`data/at-risk-manual.json` — a hand-maintained list of parcels that don't appear in legislation but are known to be threatened (leaked lists, administrative actions not yet in ePlanning, etc.). Schema matches the auto-generated file. Merged at render time.

#### 8. BLM ePlanning Monitor
Separate weekly job queries BLM ePlanning API for new disposal-category projects in the target states. Extracts project name, BLM office, and any named units mentioned in project description. Runs through the same name-matching pipeline but assigns "Administrative" risk level rather than a legislative level.

---

## Phase Build Plan

### Phase 1 — Wyoming Base Map (current, near-complete)

**Goal:** A working, deployed map of Wyoming public lands with interactive legend and hover highlighting.

**Remaining steps:**

**1.7 — Hover tooltip**
- Add MapLibre popup on `mousemove` showing `Unit_Nm` and `Mang_Name`
- Style: small dark tooltip, follows cursor, disappears on `mouseleave`
- Test: hover over BLM parcel, verify correct unit name appears

**1.8 — Click panel**
- On click of any polygon, show a right-side panel with: unit name, agency, acreage (formatted), category
- Panel has close button and collapses cleanly
- This is the anchor point for Phase 3 news integration
- Test: click NPS parcel, verify Grand Teton or Yellowstone data appears correctly

**1.9 — Production deploy**
- Upload `pad-us-wy.pmtiles` to Cloudflare R2 (confirm size, bucket, public URL)
- Deploy `public/` to Cloudflare Pages
- Update map URL in `index.html` from `localhost:8080` to R2 URL
- Test: visit live Pages URL, verify tiles load, all interactions work
- Test: verify R2 `Cache-Control: public, max-age=86400` header is set

**1.10 — Commit and document**
- Commit all Phase 1 changes
- Update this document's status
- Snapshot the Wyoming PMTiles pipeline steps so any state can be processed the same way

---

### Phase 2 — At-Risk Border Layer

**Goal:** A spectrum of risk-level outlines on the map, driven by real legislation and BLM administrative data.

**2.1 — MapLibre risk layer (rendering first, data second)**
- Add a `padus-risk` line layer to `index.html` sourced from `at-risk.geojson` (R2 URL)
- Implement the 5-level border style spectrum using MapLibre `match` expression on `risk_level`:
  - Level 1: dashed, 1px, amber 40% opacity
  - Level 2: solid, 1.5px, amber 70%
  - Level 3: solid, 2px, orange 80%
  - Level 4: solid, 3px, red-orange 90%
  - Level 5: solid, 4px, red 100%
  - Administrative: dotted, 1px, blue-gray 50%
  - Baseline: dotted, 0.5px, gray 30%
- Seed with a hand-crafted `at-risk.geojson` of 3–5 known Wyoming parcels for visual testing
- Test: verify all 7 border styles render correctly at different zoom levels

**2.2 — PAD-US unit name index builder**
- `scripts/build_name_index.py`: reads `data/pad-us-wy.geojson`, extracts unique `Unit_Nm` values, writes `data/unit-name-index.json`
- Index includes: unit name, feature count, total acres, agency, bounding box
- Test: run script, verify index contains expected Wyoming units (Bridger-Teton, Thunder Basin, Grand Teton, Yellowstone, etc.)
- Test: verify no unit name is missing from the PAD-US data

**2.3 — BLM NLCS baseline disposal layer**
- Download BLM NLCS national data, filter for disposal-designated parcels in Wyoming
- Add as lowest risk level ("Baseline") to `at-risk.geojson`
- Test: verify disposal-designated parcels appear on map with correct baseline styling
- Test: cross-reference a known disposal-designated parcel from BLM website against map

**2.4 — Congress.gov API fetcher**
- `scripts/fetch_bills.py`: queries Congress.gov API with land-related keywords
- Outputs `data/bills-raw.json`: bill ID, title, status, last action, text URL
- Runs locally first, then wired to GitHub Actions
- Test: run manually, verify >0 relevant bills returned for past 30 days
- Test: verify bill status codes map correctly to risk levels
- Test: verify no rate limit errors (add backoff if needed)

**2.5 — Bill text extractor + name matcher**
- `scripts/match_bills.py`: for each bill in `bills-raw.json`, fetches full text, runs name-index lookup
- Outputs `data/pending-review.json`: matched pairs with confidence scores
- Test: run against a known bill that references a Wyoming land unit, verify correct match
- Test: run against a bill with no Wyoming land references, verify no false positives
- Test: run against a bill with PLSS descriptions, verify graceful handling (flags for manual)

**2.6 — Risk level classifier**
- `scripts/classify_risk.py`: reads `pending-review.json`, maps bill status → risk level, applies escalation rules
- Outputs annotated entries ready for review
- Test: verify a bill "passed committee" gets risk level 2, not 1
- Test: verify a bill attached to must-pass legislation gets minimum level 3

**2.7 — Human review script**
- `scripts/review_at_risk.py`: CLI tool that steps through `pending-review.json`, shows each match with bill context, accepts/rejects
- Accepted items merge into `data/at-risk.geojson`
- Rejected items log to `data/false-positives.json`
- Test: run review on a batch of 10 pending matches, verify geojson updates correctly

**2.8 — at-risk.geojson generator**
- `scripts/generate_at_risk.py`: takes reviewed matches, joins against PAD-US geometries, writes final `at-risk.geojson`
- Merges auto-generated matches with `data/at-risk-manual.json`
- Test: output file is valid GeoJSON, loads in QGIS/Mapshaper cleanly
- Test: load in browser, verify all risk levels render as expected

**2.9 — BLM ePlanning monitor**
- `scripts/fetch_eplanning.py`: queries BLM ePlanning API for disposal-category projects by state
- Extracts project name, office, description, runs through name matcher
- Outputs to same `pending-review.json` pipeline with source tag "eplanning"
- Test: verify at least one Wyoming disposal project is returned
- Test: verify administrative-level styling on map for ePlanning-sourced items

**2.10 — GitHub Actions automation**
- `.github/workflows/update-at-risk.yml`: daily cron, runs fetch → match → classify → generate pipeline
- Skips human review step for high-confidence matches (confidence > 0.85); queues others
- Uploads output to R2
- Sends summary to GitHub Actions log (bill count, match count, new items, skipped)
- Test: trigger manually, verify full pipeline runs under 5 minutes
- Test: verify R2 upload succeeds and map updates

---

### Phase 3 — News Pin Layer

**Goal:** Dots on the map where active news coverage exists, linked to specific land units.

**3.1 — RSS source list**
- Curate 8–12 RSS feeds from credible conservation/public lands sources:
  - High Country News, Wilderness Society, Conservation Lands Foundation
  - Center for Western Priorities, National Wildlife Federation
  - BLM news releases, USFS news releases
- Store as `scripts/rss-sources.json` (hardcoded, never pulled from external config per CLAUDE.md)
- Test: manually fetch each feed, verify it returns valid RSS/Atom

**3.2 — RSS fetcher**
- `scripts/fetch_news.py`: fetches all feeds, deduplicates by URL, outputs `data/stories-raw.json`
- Fields: title, URL, published date, source, description excerpt
- Test: run manually, verify >0 stories returned, no duplicate URLs

**3.3 — Geographic tagger**
- `scripts/tag_stories.py`: scans each story title + description against the unit name index
- Outputs `data/stories-tagged.json`: each story with matched unit names and confidence
- Stories with no land match are discarded (not shown on map)
- Stories with multiple matches get a pin at the centroid of each matched unit
- Test: run against a known story about Bridger-Teton, verify correct tag
- Test: run against a generic story with no land names, verify it is discarded

**3.4 — stories.json generator + review gate**
- `scripts/generate_stories.py`: joins tagged stories with unit centroids from name index
- Outputs `data/stories.json`: array of `{lat, lng, title, url, unit_nm, source, date}`
- Human review: same lightweight CLI pattern as at-risk review
- Test: output loads correctly as GeoJSON point features in browser

**3.5 — Pin layer in MapLibre**
- Add `padus-news` symbol layer to `index.html`: small dot markers, clustered at low zoom
- Click a dot (or cluster) → click panel shows story title, source, date, link
- Pins are visually distinct from the at-risk borders (dots, not outlines)
- Test: verify pins appear over correct geographic areas
- Test: verify clustering works at zoom 5, individual pins visible at zoom 10+

**3.6 — GitHub Actions automation**
- `.github/workflows/update-news.yml`: daily cron, fetch → tag → generate → upload
- Test: trigger manually, verify `stories.json` on R2 updates

---

### Phase 4 — UX Polish & Advocacy Features

**Goal:** Make the map shareable, actionable, and credible enough for journalists and advocates to use.

**4.1 — Click panel enrichment**
- For each major named unit, add a short plain-language description of what the land is used for (recreation, wildlife habitat, watershed, cultural heritage)
- Stored as `data/unit-descriptions.json` — manually curated for top 50 Wyoming units to start
- Panel shows: name, agency, acreage, category, description, risk level if applicable, related news if available

**4.2 — Mobile layout**
- Legend collapses to a toggle button on small screens
- Click panel slides up from bottom (sheet pattern) on mobile
- Test on iPhone Safari and Android Chrome

**4.3 — Embed code**
- Add a "Share / Embed" button that copies an `<iframe>` snippet
- The embedded map should work without the legend UI or with a minimal version
- Test: embed in a plain HTML test page, verify tiles load via R2 CORS headers

**4.4 — Active comment period links**
- When a land unit has an active public comment period (BLM NEPA, Forest Plan revision), show a prominent "Submit a Comment →" link in the click panel
- Comment period data: scraped from BLM ePlanning and stored in `data/comment-periods.json`
- Test: find one active Wyoming comment period, verify link appears in correct panel

**4.5 — Representative lookup**
- Click panel includes: "Contact your representative about this land"
- Uses browser geolocation (with permission) or the clicked parcel's state to link to the correct House member and Senators on congress.gov
- No personal data collected, no API key needed — direct links only

---

## Data Sources & Free Tier Summary

| Source | What we use it for | Cost | Rate limit |
|---|---|---|---|
| PAD-US (USGS) | Base polygon data | Free | None — download once |
| BLM NLCS | Disposal designations | Free | None — download periodically |
| BLM ePlanning API | Active admin actions | Free | Reasonable use |
| Congress.gov API | Bill text + status | Free | 5,000 req/hr (no key), higher with key |
| OpenFreeMap | Base map tiles | Free | No stated limit |
| Cloudflare R2 | PMTiles + JSON hosting | Free (10GB, 10M reads) | — |
| Cloudflare Pages | Frontend hosting | Free (500 builds/mo) | — |
| GitHub Actions | Automation pipelines | Free (public repo) | — |

**GitHub Actions budget:** Each daily pipeline should run under 5 minutes. At 2 pipelines/day (at-risk + news), that's ~300 minutes/month — well within unlimited free tier for public repos.

**R2 budget:** PMTiles (~30MB per state) + GeoJSON files (<5MB combined). Wyoming is ~35MB. Even at 50 states + data files, total storage is well under 2GB.

---

## Technical Stack Summary

| Layer | Technology |
|---|---|
| Map renderer | MapLibre GL JS v5.24.0 |
| Tile format | PMTiles (HTTP range requests) |
| Tile hosting | Cloudflare R2 |
| Frontend hosting | Cloudflare Pages |
| Base tiles | OpenFreeMap (liberty style) |
| GDB → GeoJSON | pyogrio + geopandas (local venv) |
| GeoJSON → PMTiles | Tippecanoe (WSL) → PMTiles CLI |
| Data pipelines | Python 3, GitHub Actions |
| Congress API client | `requests` (standard lib) |
| Name matching | Python `difflib` + custom index lookup |
| Frontend JS | Vanilla JS (no framework) |

---

## Key Design Decisions

**Why two separate visual languages (borders vs. dots)?**  
Borders answer "what land is legally at risk." Dots answer "what is being discussed right now." These are different questions and users should never confuse them. A parcel can have a news dot without a risk border (covered in the news but no active legislation). A parcel can have a risk border without a news dot (bill exists but coverage is thin). When both exist, the combination is the most urgent signal.

**Why a human review gate on the legislation pipeline?**  
A false positive — highlighting a land unit as "at risk" when it isn't — is more damaging to credibility than a missed match. The review gate is a lightweight CLI step, not a bureaucratic process, but it prevents the map from becoming unreliable. As false-positive rates drop over time (tracked in `false-positives.json`), the confidence threshold for auto-publishing can be raised.

**Why start with Wyoming?**  
Simpler, less fragmented land ownership than most western states. Good agency variety (BLM, USFS, NPS, FWS, Tribal, State). Same data architecture applies to all 50 states — expanding is a data pipeline task, not a code change.

**Why Vite + Vanilla JS?**  
Vanilla JS keeps the frontend logic clean and avoids the overhead of a heavy reactive framework like React, which isn't necessary for a map-heavy application. However, deploying a monolithic 1,200-line HTML file is terrible for long-term maintainability. We use **Vite** purely as a dev-server and bundler to allow us to split our codebase into clean, modular ES files (`map.js`, `ui.js`, `data.js`). The final Cloudflare Pages deploy is still just a fast, optimized static bundle.
