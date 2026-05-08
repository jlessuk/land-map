#!/usr/bin/env python3
"""
generate_stories.py
Merges auto-tagged news with any existing stories and writes four output files:

  public/data/stories.json          flat story array (info-panel + news panel)
  public/data/stories-by-unit.json  unit_name → [story_ids]
  public/data/stories.geojson       GeoJSON Point per unit (map news pins)
  public/data/search-index.json     compact unit list for the browser search bar

Usage:
    scripts/venv/Scripts/python.exe scripts/generate_stories.py
"""

import json
import hashlib
import sys
from datetime import datetime, timezone, date
from pathlib import Path

ROOT          = Path(__file__).resolve().parent.parent
TAGGED_PATH   = ROOT / "data" / "news-tagged.json"
INDEX_PATH    = ROOT / "data" / "unit-name-index.json"
STORIES_PATH  = ROOT / "public" / "data" / "stories.json"
BY_UNIT_PATH  = ROOT / "public" / "data" / "stories-by-unit.json"
OUT_STORIES   = ROOT / "public" / "data" / "stories.json"
OUT_BY_UNIT   = ROOT / "public" / "data" / "stories-by-unit.json"
OUT_GEOJSON   = ROOT / "public" / "data" / "stories.geojson"
OUT_SEARCH    = ROOT / "public" / "data" / "search-index.json"

FOCUS_AGENCIES    = {"BLM", "USFS", "NPS", "FWS"}
SEARCH_MIN_LEN    = 8    # min unit name length for search index
SEARCH_MIN_ACRES  = 100  # skip tiny slivers

# URLs confirmed as false positives — matched a unit name that appears in the
# article in a non-public-lands context (e.g. "Anchorage Field Office" → FBI).
BLOCKED_URLS: set[str] = {
    "https://alaskabeacon.com/2026/04/29/internet-crimes-on-the-rise-in-alaska-fbi-report-shows/",
}


def url_id(url):
    return "s-" + hashlib.sha1(url.encode()).hexdigest()[:8]


def centroid(bounds):
    if not bounds or len(bounds) < 4:
        return None
    return [
        round((bounds[0] + bounds[2]) / 2, 5),
        round((bounds[1] + bounds[3]) / 2, 5),
    ]


def days_old(date_str):
    if not date_str:
        return 9999
    try:
        d = datetime.strptime(date_str, "%Y-%m-%d").date()
        return (date.today() - d).days
    except ValueError:
        return 9999


def build_index_lookup(unit_index):
    lookup = {}
    for k, v in unit_index.items():
        lookup[k.lower()] = (k, v)
    return lookup


def find_bounds(unit_nm, unit_index, norm_lookup):
    if unit_nm in unit_index:
        return unit_nm, unit_index[unit_nm]
    nm_lower = unit_nm.lower()
    if nm_lower in norm_lookup:
        k, v = norm_lookup[nm_lower]
        return k, v
    for key_lower, (key, meta) in norm_lookup.items():
        if nm_lower in key_lower or key_lower in nm_lower:
            return key, meta
    return None, None


def main():
    # Load existing stories (always preserved)
    existing_stories = []
    existing_urls    = set()
    if STORIES_PATH.exists():
        raw = json.loads(STORIES_PATH.read_text(encoding="utf-8"))
        existing_stories = [s for s in raw if s.get("url") not in BLOCKED_URLS]
        existing_urls    = {s["url"] for s in existing_stories if s.get("url")}
    print(f"Loaded {len(existing_stories)} existing stories")

    existing_by_unit = {}
    if BY_UNIT_PATH.exists():
        existing_by_unit = json.loads(BY_UNIT_PATH.read_text(encoding="utf-8"))

    tagged = []
    if TAGGED_PATH.exists():
        tagged = json.loads(TAGGED_PATH.read_text(encoding="utf-8"))
        print(f"Loaded {len(tagged)} tagged articles")
    else:
        print("No news-tagged.json — generating from existing stories only")

    if not INDEX_PATH.exists():
        print("ERROR: unit-name-index.json not found.", file=sys.stderr)
        sys.exit(1)
    print("Loading unit name index ...")
    unit_index  = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    norm_lookup = build_index_lookup(unit_index)
    print(f"  {len(unit_index):,} unit names")

    # ── Backfill agency on existing stories that were saved without it ───────
    for s in existing_stories:
        if not s.get("agency"):
            _, meta = find_bounds(s["unit_name"], unit_index, norm_lookup)
            if meta and meta.get("agency"):
                s["agency"] = meta["agency"]

    # ── Merge stories ────────────────────────────────────────────────────────
    stories = list(existing_stories)
    new_count = 0
    unit_meta_from_tags = {}

    for article in tagged:
        if article["url"] in existing_urls or article["url"] in BLOCKED_URLS:
            continue

        matched = [m for m in article.get("matched_units", [])
                   if m.get("agency") in FOCUS_AGENCIES]
        if not matched:
            continue

        for m in matched:
            if m["unit_nm"] not in unit_meta_from_tags and m.get("bounds"):
                unit_meta_from_tags[m["unit_nm"]] = {
                    "agency":      m["agency"],
                    "bounds":      m["bounds"],
                    "state_nm":    m.get("state_nm"),
                    "total_acres": m.get("total_acres"),
                }

        primary = matched[0]
        sid = url_id(article["url"])
        stories.append({
            "id":        sid,
            "unit_name": primary["unit_nm"],
            "agency":    primary["agency"],
            "headline":  article["title"],
            "source":    article["source"],
            "url":       article["url"],
            "date":      article.get("published") or "",
            "summary":   article.get("summary") or "",
            "tags":      [],
            "approved":  False,
        })
        existing_urls.add(article["url"])
        new_count += 1

    print(f"Added {new_count} auto-matched stories  |  Total: {len(stories)}")

    # ── Build stories-by-unit ────────────────────────────────────────────────
    by_unit: dict[str, list[str]] = {}

    for unit, ids in existing_by_unit.items():
        by_unit.setdefault(unit, [])
        for sid in ids:
            if sid not in by_unit[unit]:
                by_unit[unit].append(sid)

    for s in stories:
        unit = s["unit_name"]
        by_unit.setdefault(unit, [])
        if s["id"] not in by_unit[unit]:
            by_unit[unit].append(s["id"])

    for article in tagged:
        if article["url"] not in existing_urls:
            continue
        sid = url_id(article["url"])
        matched = [m for m in article.get("matched_units", [])
                   if m.get("agency") in FOCUS_AGENCIES]
        for m in matched[1:]:
            unit = m["unit_nm"]
            by_unit.setdefault(unit, [])
            if sid not in by_unit[unit]:
                by_unit[unit].append(sid)

    # ── Build GeoJSON pins ───────────────────────────────────────────────────
    today = date.today()
    features = []
    no_bounds = []

    for unit_nm, ids in by_unit.items():
        meta = unit_meta_from_tags.get(unit_nm)
        if not meta:
            _, found = find_bounds(unit_nm, unit_index, norm_lookup)
            if found:
                meta = found

        coords = centroid(meta.get("bounds")) if meta else None
        if not coords:
            no_bounds.append(unit_nm)
            continue

        unit_stories = [s for s in stories if s["id"] in ids]
        dates = sorted([s["date"] for s in unit_stories if s.get("date")], reverse=True)
        latest = dates[0] if dates else ""

        age = days_old(latest)

        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": coords},
            "properties": {
                "unit_name":   unit_nm,
                "agency":      meta.get("agency", "BLM"),
                "state_nm":    meta.get("state_nm") or "",
                "total_acres": meta.get("total_acres"),
                "story_count": len(ids),
                "latest_date": latest,
                "days_old":    age,
            },
        })

    if no_bounds:
        print(f"  No bounds for {len(no_bounds)} unit(s): {', '.join(no_bounds[:5])}")

    geojson = {
        "type": "FeatureCollection",
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "features": features,
    }

    # ── Build search index (federal units only, compact) ─────────────────────
    search_entries = []
    for name, meta in unit_index.items():
        if meta.get("agency") not in FOCUS_AGENCIES:
            continue
        if len(name) < SEARCH_MIN_LEN:
            continue
        acres = meta.get("total_acres") or 0
        if acres < SEARCH_MIN_ACRES:
            continue
        b = meta.get("bounds")
        if not b or len(b) < 4:
            continue
        search_entries.append({
            "n": name,
            "a": meta["agency"],
            "b": [round(x, 4) for x in b],
        })

    # Sort alphabetically for predictable binary search later if needed
    search_entries.sort(key=lambda x: x["n"])

    # ── Write all outputs ────────────────────────────────────────────────────
    OUT_STORIES.parent.mkdir(parents=True, exist_ok=True)

    with open(OUT_STORIES, "w", encoding="utf-8") as f:
        json.dump(stories, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(stories)} stories       -> {OUT_STORIES}")

    with open(OUT_BY_UNIT, "w", encoding="utf-8") as f:
        json.dump(by_unit, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(by_unit)} units         -> {OUT_BY_UNIT}")

    with open(OUT_GEOJSON, "w", encoding="utf-8") as f:
        json.dump(geojson, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(features)} pins         -> {OUT_GEOJSON}")

    with open(OUT_SEARCH, "w", encoding="utf-8") as f:
        json.dump(search_entries, f, separators=(",", ":"), ensure_ascii=False)
    kb = OUT_SEARCH.stat().st_size / 1024
    print(f"Saved {len(search_entries):,} search entries -> {OUT_SEARCH}  ({kb:.0f} KB)")


if __name__ == "__main__":
    main()
