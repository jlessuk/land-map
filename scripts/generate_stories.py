#!/usr/bin/env python3
"""
generate_stories.py
STATUS: PARKED — works, not the primary story path (Cowork research is). See docs/OPERATIONS.md.
Publishes newly-discovered articles to the Cloudflare D1 story queue via the
land-map-upload Worker's /ingest endpoint, and regenerates the unit search
index for the browser search bar.

Candidates land with status='pending' and no unit/summary — matching them to
a land unit and writing a summary is a manual step in the review UI, done by
someone who's actually read the article. Dedup by URL happens in D1:
re-ingesting an already-seen URL is a no-op regardless of its current status,
so a rejected story stays rejected if the same article turns up again.

Usage:
    scripts/venv/Scripts/python.exe scripts/generate_stories.py
"""

import json
import os
import sys
from pathlib import Path

import requests

ROOT       = Path(__file__).resolve().parent.parent
RAW_PATH   = ROOT / "data" / "news-raw.json"
INDEX_PATH = ROOT / "data" / "unit-name-index.json"
OUT_SEARCH = ROOT / "public" / "data" / "search-index.json"

WORKER_URL = "https://land-map-upload.jonahdaxlessuk.workers.dev"

FOCUS_AGENCIES   = {"BLM", "USFS", "NPS", "FWS"}
SEARCH_MIN_LEN   = 8    # min unit name length for search index
SEARCH_MIN_ACRES = 100  # skip tiny slivers


def get_secret():
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.startswith("UPLOAD_SECRET="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    secret = os.environ.get("UPLOAD_SECRET")
    if secret:
        return secret
    print("ERROR: UPLOAD_SECRET not found in .env or environment.", file=sys.stderr)
    sys.exit(1)


def build_candidates(articles):
    return [
        {
            "url":      a["url"],
            "headline": a["title"],
            "source":   a["source"],
            "date":     a.get("published") or "",
            "query":    a.get("query"),
        }
        for a in articles
    ]


def publish_candidates(candidates):
    secret = get_secret()
    r = requests.post(
        f"{WORKER_URL}/ingest",
        headers={"Authorization": f"Bearer {secret}"},
        json=candidates,
        timeout=30,
    )
    r.raise_for_status()
    result = r.json()
    print(f"  Ingested: {result['inserted']} new, {result['skipped']} already existed")


def build_search_index(unit_index):
    entries = []
    for name, meta in unit_index.items():
        if meta.get("agency") not in FOCUS_AGENCIES:
            continue
        if len(name) < SEARCH_MIN_LEN:
            continue
        if (meta.get("total_acres") or 0) < SEARCH_MIN_ACRES:
            continue
        bounds = meta.get("bounds")
        if not bounds or len(bounds) < 4:
            continue
        entries.append({
            "n": name,
            "a": meta["agency"],
            "b": [round(x, 4) for x in bounds],
            "s": meta.get("state_nm"),
            "t": meta.get("total_acres"),
        })
    entries.sort(key=lambda x: x["n"])
    return entries


def main():
    articles = []
    if RAW_PATH.exists():
        articles = json.loads(RAW_PATH.read_text(encoding="utf-8"))
        print(f"Loaded {len(articles)} candidate articles")
    else:
        print("No news-raw.json — nothing to publish.")

    candidates = build_candidates(articles)
    print(f"{len(candidates)} candidate stories to ingest")
    if candidates:
        publish_candidates(candidates)

    if not INDEX_PATH.exists():
        print("ERROR: unit-name-index.json not found.", file=sys.stderr)
        sys.exit(1)
    unit_index = json.loads(INDEX_PATH.read_text(encoding="utf-8"))

    search_entries = build_search_index(unit_index)
    OUT_SEARCH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_SEARCH, "w", encoding="utf-8") as f:
        json.dump(search_entries, f, separators=(",", ":"), ensure_ascii=False)
    kb = OUT_SEARCH.stat().st_size / 1024
    print(f"Saved {len(search_entries):,} search entries -> {OUT_SEARCH}  ({kb:.0f} KB)")


if __name__ == "__main__":
    main()
