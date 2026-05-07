#!/usr/bin/env python3
"""
generate_stories.py
Merges auto-tagged news with hand-approved stories and writes three output files:

  public/data/stories.json          flat story array (info-panel cards)
  public/data/stories-by-unit.json  unit_name → [story_ids]
  public/data/stories.geojson       GeoJSON Point per unit (map news pins)

Hand-approved stories in the existing stories.json are always preserved.
Auto-tagged stories from news-tagged.json are merged in, deduped by URL.

Usage:
    scripts/venv/Scripts/python.exe scripts/generate_stories.py
"""

import json
import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT         = Path(__file__).resolve().parent.parent
TAGGED_PATH  = ROOT / "data" / "news-tagged.json"
INDEX_PATH   = ROOT / "data" / "unit-name-index.json"
STORIES_PATH = ROOT / "public" / "data" / "stories.json"
BY_UNIT_PATH = ROOT / "public" / "data" / "stories-by-unit.json"
OUT_STORIES  = ROOT / "public" / "data" / "stories.json"
OUT_BY_UNIT  = ROOT / "public" / "data" / "stories-by-unit.json"
OUT_GEOJSON  = ROOT / "public" / "data" / "stories.geojson"

FOCUS_AGENCIES = {"BLM", "USFS", "NPS", "FWS"}


def url_id(url):
    return "s-" + hashlib.sha1(url.encode()).hexdigest()[:8]


def centroid(bounds):
    if not bounds or len(bounds) < 4:
        return None
    return [
        round((bounds[0] + bounds[2]) / 2, 5),
        round((bounds[1] + bounds[3]) / 2, 5),
    ]


def build_index_lookup(unit_index):
    """Build a normalised key → meta dict for fuzzy unit name lookups."""
    lookup = {}
    for k, v in unit_index.items():
        lookup[k.lower()] = (k, v)
    return lookup


def find_bounds(unit_nm, unit_index, norm_lookup):
    """Return (canonical_name, meta) for a unit, or (None, None)."""
    # 1. Exact
    if unit_nm in unit_index:
        return unit_nm, unit_index[unit_nm]
    # 2. Case-insensitive
    nm_lower = unit_nm.lower()
    if nm_lower in norm_lookup:
        k, v = norm_lookup[nm_lower]
        return k, v
    # 3. Substring — unit_nm is contained in an index key (e.g. "Teton NF" ⊂ "Bridger-Teton NF")
    for key_lower, (key, meta) in norm_lookup.items():
        if nm_lower in key_lower or key_lower in nm_lower:
            return key, meta
    return None, None


def main():
    # Load existing hand-approved stories (always preserved)
    existing_stories = []
    existing_urls    = set()
    if STORIES_PATH.exists():
        existing_stories = json.loads(STORIES_PATH.read_text(encoding="utf-8"))
        existing_urls    = {s["url"] for s in existing_stories if s.get("url")}
    print(f"Loaded {len(existing_stories)} existing stories")

    # Load existing by-unit mapping (preserve any extra cross-unit links)
    existing_by_unit = {}
    if BY_UNIT_PATH.exists():
        existing_by_unit = json.loads(BY_UNIT_PATH.read_text(encoding="utf-8"))

    # Load auto-tagged articles (optional — skip gracefully if not present)
    tagged = []
    if TAGGED_PATH.exists():
        tagged = json.loads(TAGGED_PATH.read_text(encoding="utf-8"))
        print(f"Loaded {len(tagged)} tagged articles")
    else:
        print("No news-tagged.json found — generating from existing stories only")

    # Load unit name index for bounds lookups
    if not INDEX_PATH.exists():
        print("ERROR: unit-name-index.json not found. Run build_name_index.py first.", file=sys.stderr)
        sys.exit(1)
    print("Loading unit name index ...")
    unit_index  = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    norm_lookup = build_index_lookup(unit_index)
    print(f"  {len(unit_index):,} unit names")

    # ── Merge stories ────────────────────────────────────────────────────────
    stories = list(existing_stories)
    new_count = 0

    # unit_nm → {agency, bounds, state_nm, total_acres} — collected from tagged matches
    unit_meta_from_tags = {}

    for article in tagged:
        if article["url"] in existing_urls:
            continue

        matched = [m for m in article.get("matched_units", [])
                   if m.get("agency") in FOCUS_AGENCIES]
        if not matched:
            continue

        # Collect unit metadata from every match
        for m in matched:
            if m["unit_nm"] not in unit_meta_from_tags and m.get("bounds"):
                unit_meta_from_tags[m["unit_nm"]] = {
                    "agency":      m["agency"],
                    "bounds":      m["bounds"],
                    "state_nm":    m.get("state_nm"),
                    "total_acres": m.get("total_acres"),
                }

        # Add story once, primary unit = first match
        primary = matched[0]
        sid = url_id(article["url"])
        stories.append({
            "id":        sid,
            "unit_name": primary["unit_nm"],
            "headline":  article["title"],
            "source":    article["source"],
            "url":       article["url"],
            "date":      article.get("published") or "",
            "tags":      [],
            "approved":  False,
        })
        existing_urls.add(article["url"])
        new_count += 1

    print(f"Added {new_count} auto-matched stories  |  Total: {len(stories)}")

    # ── Build stories-by-unit ────────────────────────────────────────────────
    by_unit: dict[str, list[str]] = {}

    # Start from existing mapping (preserves hand-curated cross-unit links)
    for unit, ids in existing_by_unit.items():
        by_unit.setdefault(unit, [])
        for sid in ids:
            if sid not in by_unit[unit]:
                by_unit[unit].append(sid)

    # Add each new story to its primary unit
    for s in stories:
        unit = s["unit_name"]
        by_unit.setdefault(unit, [])
        if s["id"] not in by_unit[unit]:
            by_unit[unit].append(s["id"])

    # For auto-tagged articles that matched multiple units, add cross-unit links
    for article in tagged:
        if article["url"] not in existing_urls:
            continue  # wasn't added (duplicate or no federal match)
        # find the story id
        sid = url_id(article["url"])
        matched = [m for m in article.get("matched_units", [])
                   if m.get("agency") in FOCUS_AGENCIES]
        for m in matched[1:]:   # skip primary (already added above)
            unit = m["unit_nm"]
            by_unit.setdefault(unit, [])
            if sid not in by_unit[unit]:
                by_unit[unit].append(sid)

    # ── Build GeoJSON pins (one Point per unit) ──────────────────────────────
    features = []
    no_bounds = []

    for unit_nm, ids in by_unit.items():
        # Look up bounds: prefer tag-derived meta, fall back to index search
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

        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": coords},
            "properties": {
                "unit_name":   unit_nm,
                "agency":      meta.get("agency", "BLM"),
                "state_nm":    meta.get("state_nm") or "",
                "total_acres": meta.get("total_acres"),
                "story_count": len(ids),
                "latest_date": dates[0] if dates else "",
            },
        })

    if no_bounds:
        print(f"  No bounds for {len(no_bounds)} unit(s) — skipped pins: {', '.join(no_bounds[:5])}")

    geojson = {
        "type": "FeatureCollection",
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "features": features,
    }

    # ── Write outputs ────────────────────────────────────────────────────────
    OUT_STORIES.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_STORIES, "w", encoding="utf-8") as f:
        json.dump(stories, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(stories)} stories  -> {OUT_STORIES}")

    with open(OUT_BY_UNIT, "w", encoding="utf-8") as f:
        json.dump(by_unit, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(by_unit)} units   -> {OUT_BY_UNIT}")

    with open(OUT_GEOJSON, "w", encoding="utf-8") as f:
        json.dump(geojson, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(features)} pin(s) -> {OUT_GEOJSON}")


if __name__ == "__main__":
    main()
