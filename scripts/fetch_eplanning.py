#!/usr/bin/env python3
"""
fetch_eplanning.py  (step 2.9)

Queries the Federal Register API for BLM NEPA notices that signal potential
land disposal or administrative action — the "Administrative" risk level in
the at-risk pipeline.

BLM's ePlanning portal has no public API (fully client-side rendered), so we
use the Federal Register instead. Every formal BLM NEPA action — NOIs, scoping
notices, draft/final EIS documents, Records of Decision — must be published
there, making it a complete and reliable substitute.

Disposal-related patterns we look for:
  - Proposed land disposals, sales, or conveyances
  - Resource Management Plan amendments proposing disposal
  - Land transfers to state or private ownership
  - Environmental reviews for disposal-designated parcels (NLCS baseline)

API docs: https://www.federalregister.gov/developers/api/v1

Usage:
    scripts/venv/Scripts/python.exe scripts/fetch_eplanning.py

Output: data/eplanning-raw.json
    List of Federal Register document dicts (filtered to disposal-relevant).

Test:
    At least one document returned; no request errors; all entries have
    document_number, title, abstract, publication_date, and html_url fields.
"""

import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

ROOT     = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "eplanning-raw.json"

API_BASE = "https://www.federalregister.gov/api/v1"

# Only look at BLM documents
AGENCY_SLUG = "bureau-of-land-management"

# Document types to capture — Notices and Rules cover NOIs, scoping, EIS, RODs
DOC_TYPES = ["NOTICE", "RULE", "PRORULE"]

# Terms that indicate a disposal / transfer / administrative action.
# The API full-text search (conditions[term]) ORs multiple calls together.
# We make one call per term and deduplicate by document_number.
DISPOSAL_TERMS = [
    "land disposal",
    "land transfer",
    "land conveyance",
    "land sale",
    "disposal action",
    "disposal boundary",
    "resource management plan amendment",
    "notice of intent",          # NOI is the first step in an EIS / disposal
    "draft environmental impact statement",
    "final environmental impact statement",
    "record of decision",
]

# How far back to look (90 days gives good coverage of active NEPA processes)
DEFAULT_LOOKBACK_DAYS = 90

# Fields to retrieve — abstract is the most useful for name matching
FIELDS = [
    "document_number",
    "title",
    "abstract",
    "action",
    "publication_date",
    "html_url",
    "pdf_url",
    "agency_names",
    "type",
    "subtype",
]

PAUSE = 0.3   # seconds between API calls


def fetch_by_term(term, from_date, session):
    """
    Fetch BLM documents matching a single search term.
    Returns a list of document dicts.
    """
    params = {
        "conditions[agencies][]":     AGENCY_SLUG,
        "conditions[term]":           term,
        "conditions[publication_date][gte]": from_date,
        "fields[]":                   FIELDS,
        "per_page":                   1000,
        "order":                      "newest",
    }
    for doc_type in DOC_TYPES:
        params.setdefault("conditions[type][]", [])
        if isinstance(params["conditions[type][]"], list):
            params["conditions[type][]"].append(doc_type)

    url = f"{API_BASE}/documents.json"
    try:
        resp = session.get(url, params=params, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"  WARNING: request failed for term '{term}': {e}", file=sys.stderr)
        return []

    data = resp.json()
    results = data.get("results", [])
    count   = data.get("count", len(results))
    print(f"  '{term}' -> {count} documents")
    return results


def is_disposal_relevant(doc):
    """
    Secondary filter: check title + abstract for explicit disposal language.
    Filters out false positives from broad NOI matches (e.g. grazing NOIs).
    """
    disposal_signals = [
        "disposal",
        "transfer to",
        "convey",
        "land sale",
        "land exchange",
        "resource management plan",
        "rmp amendment",
        "environmental impact statement",
        "record of decision",
    ]
    text = " ".join([
        doc.get("title", ""),
        doc.get("abstract", "") or "",
        doc.get("action", "") or "",
    ]).lower()
    return any(sig in text for sig in disposal_signals)


def main():
    from_date = (
        datetime.now(timezone.utc) - timedelta(days=DEFAULT_LOOKBACK_DAYS)
    ).strftime("%Y-%m-%d")

    print(f"Fetching BLM Federal Register documents since {from_date} "
          f"({DEFAULT_LOOKBACK_DAYS}-day lookback)")

    session = requests.Session()
    session.headers["User-Agent"] = (
        "land-map-pipeline/1.0 (github.com/jlessuk/land-map)"
    )

    # Fetch once per term, deduplicate by document_number
    seen = {}
    for term in DISPOSAL_TERMS:
        results = fetch_by_term(term, from_date, session)
        for doc in results:
            dn = doc.get("document_number")
            if dn and dn not in seen:
                seen[dn] = doc
        time.sleep(PAUSE)

    print(f"\n{len(seen)} unique documents before secondary filter")

    filtered = [d for d in seen.values() if is_disposal_relevant(d)]
    print(f"{len(filtered)} documents after disposal-relevance filter")

    if not filtered:
        print("WARNING: 0 disposal-relevant documents found. "
              "Try increasing DEFAULT_LOOKBACK_DAYS.", file=sys.stderr)
        # Write empty list rather than failing — pipeline continues
        OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        OUT_PATH.write_text("[]", encoding="utf-8")
        sys.exit(0)

    # Sort by publication date descending
    filtered.sort(key=lambda d: d.get("publication_date", ""), reverse=True)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(filtered, f, indent=2, ensure_ascii=False)

    kb = OUT_PATH.stat().st_size / 1024
    print(f"\nSaved -> {OUT_PATH}  ({kb:.1f} KB)")

    print(f"\nSample documents ({min(8, len(filtered))} of {len(filtered)}):")
    for doc in filtered[:8]:
        pub  = doc.get("publication_date", "")
        title = doc.get("title", "")[:85]
        print(f"  [{pub}] {title}")
        abstract = (doc.get("abstract") or "")[:100]
        if abstract:
            print(f"    {abstract}")


if __name__ == "__main__":
    main()
