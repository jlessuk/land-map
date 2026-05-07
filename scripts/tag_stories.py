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


def normalise(s):
    return re.sub(r"[\s\-–—]+", " ", s.lower()).strip()


def find_matches(text, federal_units):
    """Search text for PAD-US unit names. Returns list of match dicts."""
    text_lower = text.lower()
    text_norm  = normalise(text)

    matches = []
    seen = set()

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
