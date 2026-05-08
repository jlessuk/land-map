#!/usr/bin/env python3
"""
tag_stories.py
Matches news articles from data/news-raw.json to PAD-US land units
using data/unit-name-index.json.

Searches article title + summary for unit names (exact, then fuzzy).
Only matches federal agencies (BLM, USFS, NPS, FWS).
Minimum unit name length: 12 characters, to skip short ambiguous names.

Output: data/news-tagged.json

Usage:
    scripts/venv/Scripts/python.exe scripts/tag_stories.py
"""

import json
import re
import sys
from pathlib import Path

ROOT       = Path(__file__).resolve().parent.parent
RAW_PATH   = ROOT / "data" / "news-raw.json"
INDEX_PATH = ROOT / "data" / "unit-name-index.json"
OUT_PATH   = ROOT / "data" / "news-tagged.json"

FOCUS_AGENCIES = {"BLM", "USFS", "NPS", "FWS"}
MIN_NAME_LEN   = 12

# Common informal names / abbreviations → canonical PAD-US unit_nm.
# Checked against case-insensitive substring in article text.
# Map keys must be lowercase.
ALIASES = {
    # National Parks — informal / shortened names
    "yellowstone":            "Yellowstone National Park",
    "greater yellowstone":    "Yellowstone National Park",
    "yellowstone ecosystem":  "Yellowstone National Park",
    "grand teton":            "Grand Teton National Park",
    "tetons":                 "Grand Teton National Park",
    "grand canyon":           "Grand Canyon National Park",
    "yosemite":               "Yosemite National Park",
    "glacier national":       "Glacier National Park",
    "glacier park":           "Glacier National Park",
    "olympic national":       "Olympic National Park",
    "olympic park":           "Olympic National Park",
    "everglades":             "Everglades National Park",
    "great smoky":            "Great Smoky Mountains National Park",
    "smoky mountains":        "Great Smoky Mountains National Park",
    "death valley":           "Death Valley National Park",
    "joshua tree":            "Joshua Tree National Park",
    "zion national":          "Zion National Park",
    "bryce canyon":           "Bryce Canyon National Park",
    "arches national":        "Arches National Park",
    "canyonlands":            "Canyonlands National Park",
    "mesa verde":             "Mesa Verde National Park",
    "rocky mountain national":"Rocky Mountain National Park",
    "denali national":        "Denali National Park and Preserve",
    "katmai":                 "Katmai National Park and Preserve",
    "wrangell-st. elias":     "Wrangell-St. Elias National Park and Preserve",
    "wrangell st elias":      "Wrangell-St. Elias National Park and Preserve",
    "cape cod national":      "Cape Cod National Seashore",
    # National Monuments
    "bears ears":             "Bears Ears National Monument",
    "grand staircase":        "Grand Staircase-Escalante National Monument",
    "cascade-siskiyou":       "Cascade-Siskiyou National Monument",
    "cascade siskiyou":       "Cascade-Siskiyou National Monument",
    "organ mountains":        "Organ Mountains-Desert Peaks National Monument",
    "monument valley":        "Navajo National Monument",
    "chimney rock":           "Chimney Rock National Monument",
    "san gabriel mountains":  "San Gabriel Mountains National Monument",
    # National Wildlife Refuges
    "anwr":                   "Arctic National Wildlife Refuge",
    "arctic refuge":          "Arctic National Wildlife Refuge",
    "arctic nwr":             "Arctic National Wildlife Refuge",
    "arctic coastal plain":   "Arctic National Wildlife Refuge",
    "ruby lake":              "Ruby Lake National Wildlife Refuge",
    # National Forests
    "tongass":                "Tongass National Forest",
    "chugach national":       "Chugach National Forest",
    "flathead national":      "Flathead National Forest",
    "shoshone national":      "Shoshone National Forest",
    "bridger-teton":          "Bridger-Teton National Forest",
    "bridger teton":          "Bridger-Teton National Forest",
    "white river national":   "White River National Forest",
    "medicine bow":           "Medicine Bow-Routt National Forest",
    "cibola national":        "Cibola National Forest",
    "santa fe national":      "Santa Fe National Forest",
    "gila national":          "Gila National Forest",
    "apache-sitgreaves":      "Apache-Sitgreaves National Forest",
    "apache sitgreaves":      "Apache-Sitgreaves National Forest",
    "coconino national":      "Coconino National Forest",
    "kaibab national":        "Kaibab National Forest",
    "tonto national":         "Tonto National Forest",
    "angeles national":       "Angeles National Forest",
    "los padres":             "Los Padres National Forest",
    "sequoia national forest":"Sequoia National Forest",
    "sierra national":        "Sierra National Forest",
    "stanislaus national":    "Stanislaus National Forest",
    "plumas national":        "Plumas National Forest",
    "nez perce":              "Nez Perce-Clearwater National Forest",
    "bitterroot national":    "Bitterroot National Forest",
    "lolo national":          "Lolo National Forest",
    "helena-lewis and clark": "Helena-Lewis and Clark National Forest",
    "gallatin national":      "Gallatin National Forest",
    "superior national":      "Superior National Forest",
    "chippewa national":      "Chippewa National Forest",
    "national forest in alabama": "Talladega National Forest",
    # Wilderness / Scenic areas
    "boundary waters":        "Boundary Waters Canoe Area Wilderness",
    "bwcaw":                  "Boundary Waters Canoe Area Wilderness",
    "frank church":           "Frank Church-River of No Return Wilderness",
    "river of no return":     "Frank Church-River of No Return Wilderness",
    "bob marshall":           "Bob Marshall Wilderness",
    "the bob":                "Bob Marshall Wilderness",
    "enchantments":           "Alpine Lakes Wilderness",
    "alpine lakes":           "Alpine Lakes Wilderness",
    # BLM / Field Offices
    "red rock canyon":        "Red Rock Canyon National Conservation Area",
    "ruby mountains":         "Ruby Mountains Wilderness",
    "owyhee canyonlands":     "Owyhee Canyonlands",
    "san juan islands":       "San Juan Islands National Monument",
    "gold butte":             "Gold Butte National Monument",
    "berryessa snow mountain":"Berryessa Snow Mountain National Monument",
    "rio grande del norte":   "Rio Grande Del Norte National Monument",
    "national petroleum reserve": "National Petroleum Reserve in Alaska",
    "npra":                   "National Petroleum Reserve in Alaska",
    "npra alaska":            "National Petroleum Reserve in Alaska",
}


def normalise(s):
    return re.sub(r"[\s\-–—]+", " ", s.lower()).strip()


def find_matches(text, federal_units):
    """Search text for PAD-US unit names. Returns list of match dicts."""
    text_lower = text.lower()
    text_norm  = normalise(text)

    matches = []
    seen = set()

    # ── Alias pre-pass ────────────────────────────────────────────────────────
    # Check informal / shortened names before the full unit name scan.
    for alias, canonical in ALIASES.items():
        if canonical in seen:
            continue
        if alias in text_lower:
            meta = federal_units.get(canonical)
            if meta:
                matches.append({
                    "unit_nm":     canonical,
                    "agency":      meta["agency"],
                    "match_type":  "alias",
                    "bounds":      meta.get("bounds"),
                    "state_nm":    meta.get("state_nm"),
                    "total_acres": meta.get("total_acres"),
                })
                seen.add(canonical)

    # ── Full unit name scan ───────────────────────────────────────────────────
    for unit_nm, meta in federal_units.items():
        if unit_nm in seen:
            continue

        # Exact match (case-insensitive)
        if unit_nm.lower() in text_lower:
            matches.append({
                "unit_nm":    unit_nm,
                "agency":     meta["agency"],
                "match_type": "exact",
                "bounds":     meta.get("bounds"),
                "state_nm":   meta.get("state_nm"),
                "total_acres": meta.get("total_acres"),
            })
            seen.add(unit_nm)
            continue

        # Fuzzy match (normalised punctuation / hyphens)
        norm_nm = normalise(unit_nm)
        if len(norm_nm) >= MIN_NAME_LEN and norm_nm in text_norm:
            matches.append({
                "unit_nm":    unit_nm,
                "agency":     meta["agency"],
                "match_type": "fuzzy",
                "bounds":     meta.get("bounds"),
                "state_nm":   meta.get("state_nm"),
                "total_acres": meta.get("total_acres"),
            })
            seen.add(unit_nm)

    return matches


def main():
    for path, label in [(RAW_PATH, "news-raw.json"), (INDEX_PATH, "unit-name-index.json")]:
        if not path.exists():
            print(f"ERROR: {path} not found.", file=sys.stderr)
            sys.exit(1)

    print("Loading articles ...")
    articles = json.loads(RAW_PATH.read_text(encoding="utf-8"))
    print(f"  {len(articles)} articles")

    print("Loading unit name index ...")
    unit_index = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    print(f"  {len(unit_index):,} total unit names")

    # Pre-filter to federal agencies + minimum name length (big speed win)
    federal_units = {
        k: v for k, v in unit_index.items()
        if v.get("agency") in FOCUS_AGENCIES and len(k) >= MIN_NAME_LEN
    }
    print(f"  {len(federal_units):,} federal unit names after filtering")

    tagged = []
    total_matches = 0
    no_match = 0

    for i, article in enumerate(articles):
        text = (article.get("title") or "") + " " + (article.get("summary") or "")
        matches = find_matches(text, federal_units)

        if matches:
            tagged.append({**article, "matched_units": matches})
            total_matches += len(matches)
            names = ", ".join(m["unit_nm"] for m in matches[:3])
            suffix = " ..." if len(matches) > 3 else ""
            print(f"  [{i+1}] {article['title'][:55]:55s}  {len(matches)} match(es): {names}{suffix}")
        else:
            no_match += 1

    print(f"\n{len(tagged)}/{len(articles)} articles matched  |  {no_match} unmatched  |  {total_matches} total unit hits")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(tagged, f, indent=2, ensure_ascii=False)
    print(f"Saved -> {OUT_PATH}  ({OUT_PATH.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
