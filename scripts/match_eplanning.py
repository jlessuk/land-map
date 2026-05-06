#!/usr/bin/env python3
"""
match_eplanning.py  (step 2.9, part 2)

Scans data/eplanning-raw.json (Federal Register BLM documents) against the
PAD-US unit name index to find matches, then writes Administrative-level
entries directly to data/reviewed-matches.json alongside existing bill matches.

Why no separate review gate?
  Federal Register documents are formal NEPA publications — they're already
  official records. We still record them separately (eplanning_doc_number field)
  so they can be distinguished from Congress.gov bill matches in the output.

Match logic (mirrors match_bills.py):
  exact:  Unit name appears verbatim in title + abstract (case-insensitive)
  fuzzy:  Matches after normalising hyphens/punctuation

Risk level: 1 ("Administrative / NEPA process underway")
  Lower than any legislative risk level — indicates an active NEPA process
  that could lead to disposal but no Congressional action yet.

Usage:
    scripts/venv/Scripts/python.exe scripts/match_eplanning.py

Output: updates data/reviewed-matches.json in place (appends; no duplicates)
"""

import json
import re
import sys
from pathlib import Path

ROOT         = Path(__file__).resolve().parent.parent
RAW_PATH     = ROOT / "data" / "eplanning-raw.json"
INDEX_PATH   = ROOT / "data" / "unit-name-index.json"
MATCHES_PATH = ROOT / "data" / "reviewed-matches.json"

RISK_LEVEL = 1
RISK_LABEL = "Administrative"


# ── Text helpers (same as match_bills.py) ────────────────────────────────────

def normalise(text):
    """Lower-case, collapse whitespace, normalise hyphens/punctuation."""
    text = text.lower()
    text = re.sub(r"[-–—]", " ", text)
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def doc_text(doc):
    """Return combined searchable text for a Federal Register document."""
    return " ".join([
        doc.get("title", ""),
        doc.get("abstract", "") or "",
        doc.get("action", "") or "",
    ])


def match_type(unit_nm, text):
    """
    Return 'exact', 'fuzzy', or None.
    Exact: verbatim name appears in text (case-insensitive).
    Fuzzy: normalised name appears in normalised text.
    """
    if unit_nm.lower() in text.lower():
        return "exact"
    if normalise(unit_nm) in normalise(text):
        return "fuzzy"
    return None


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    for path, label in [(RAW_PATH, "eplanning-raw.json"),
                        (INDEX_PATH, "unit-name-index.json")]:
        if not path.exists():
            print(f"ERROR: {path} not found. Run fetch_eplanning.py and "
                  f"build_name_index.py first.", file=sys.stderr)
            sys.exit(1)

    docs  = json.loads(RAW_PATH.read_text(encoding="utf-8"))
    index = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    print(f"Loaded {len(docs)} Federal Register documents, "
          f"{len(index)} indexed unit names")

    if not docs:
        print("No eplanning documents to match — exiting.")
        return

    # Load existing matches so we don't duplicate
    existing_matches = []
    if MATCHES_PATH.exists():
        existing_matches = json.loads(MATCHES_PATH.read_text(encoding="utf-8"))

    existing_keys = {
        (m["unit_nm"], m.get("bill_id", m.get("eplanning_doc_number", "")))
        for m in existing_matches
    }
    print(f"Existing matches: {len(existing_matches)}")

    new_matches = []
    total_checked = 0

    for doc in docs:
        dn    = doc.get("document_number", "")
        text  = doc_text(doc)
        total_checked += 1

        for unit_nm, meta in index.items():
            mtype = match_type(unit_nm, text)
            if not mtype:
                continue

            key = (unit_nm, dn)
            if key in existing_keys:
                continue

            entry = {
                "unit_nm":              unit_nm,
                "agency":               meta.get("agency", ""),
                "risk_level":           RISK_LEVEL,
                "risk_label":           RISK_LABEL,
                "match_type":           mtype,
                "bill_id":              "",          # not a bill
                "bill_title":           doc.get("title", ""),
                "latest_action_date":   doc.get("publication_date", ""),
                "latest_action":        (doc.get("action") or "")[:200],
                "eplanning_doc_number": dn,
                "eplanning_url":        doc.get("html_url", ""),
                "source":               "federal-register",
            }
            new_matches.append(entry)
            existing_keys.add(key)
            print(f"  {mtype:5s} | {unit_nm} <- [{dn}] {doc.get('title','')[:60]}")

    print(f"\nChecked {total_checked} documents against {len(index)} unit names")
    print(f"New eplanning matches: {len(new_matches)}")

    all_matches = existing_matches + new_matches
    MATCHES_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(MATCHES_PATH, "w", encoding="utf-8") as f:
        json.dump(all_matches, f, indent=2, ensure_ascii=False)

    print(f"Total matches in reviewed-matches.json: {len(all_matches)}")
    print(f"Saved -> {MATCHES_PATH}")


if __name__ == "__main__":
    main()
