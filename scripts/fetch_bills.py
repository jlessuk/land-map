#!/usr/bin/env python3
"""
fetch_bills.py

Fetches all bills from the Congress.gov v3 API updated within a configurable
lookback window, filters them by land-related title keywords, and writes the
results to data/bills-raw.json.

Note: The Congress.gov /v3/bill `query` parameter does not perform keyword
filtering — it returns all bills in the date range regardless. We therefore
fetch all bills and filter locally by bill title, which is reliable and fast.

A free API key is required. Sign up at https://api.congress.gov and add it to
the project .env file as CONGRESS_API_KEY=...

Usage (local test — last 30 days):
    scripts/venv/Scripts/python.exe scripts/fetch_bills.py

Usage (daily pipeline — last 24 hours):
    scripts/venv/Scripts/python.exe scripts/fetch_bills.py --hours 24

Output: data/bills-raw.json
    Array of bill objects matching land keywords, sorted by last update desc.
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

ROOT     = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "bills-raw.json"

API_BASE = "https://api.congress.gov/v3"

# Current Congress (119th: Jan 2025 – Jan 2027)
CONGRESS = 119

# Max results per API page (API maximum)
PAGE_LIMIT = 250

# Seconds between requests — well within 5,000 req/hr limit
REQUEST_PAUSE = 0.2

# Title keywords — a bill is kept if its title contains ANY of these (case-insensitive).
# These are specific enough to avoid false positives while broad enough to catch
# relevant land disposal, transfer, monument, and wilderness legislation.
TITLE_KEYWORDS = [
    "federal land",
    "public land",
    "national monument",
    "national forest",
    "national park",
    "national wildlife refuge",
    "wilderness",
    "bureau of land management",
    "land disposal",
    "land transfer",
    "land conveyance",
    "land sale",
    "land exchange",
    "land management",
    "conservation area",
    "recreation area",
    "wild and scenic river",
    "grazing land",
    "national grassland",
    "special management area",
]


def get_api_key():
    """Return API key from environment or .env file. Exit with error if missing."""
    key = os.environ.get("CONGRESS_API_KEY")
    if key:
        return key
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line.startswith("CONGRESS_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    print("ERROR: Congress.gov requires a free API key.", file=sys.stderr)
    print("  Sign up at: https://api.congress.gov", file=sys.stderr)
    print("  Then add to .env:  CONGRESS_API_KEY=your_key_here", file=sys.stderr)
    sys.exit(1)


def is_land_related(title):
    """Return True if the bill title contains any land-related keyword."""
    title_lower = title.lower()
    return any(kw in title_lower for kw in TITLE_KEYWORDS)


def fetch_all_bills(from_dt, api_key, session):
    """
    Fetch all bills from the 119th Congress updated on or after from_dt.
    Returns a list of raw bill dicts.
    """
    params = {
        "format":       "json",
        "limit":        PAGE_LIMIT,
        "sort":         "updateDate desc",
        "fromDateTime": from_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "congress":     CONGRESS,
        "api_key":      api_key,
    }

    url = f"{API_BASE}/bill"
    all_bills = []
    offset = 0
    page = 1

    while True:
        params["offset"] = offset
        try:
            resp = session.get(url, params=params, timeout=30)
            resp.raise_for_status()
        except requests.RequestException as e:
            print(f"  ERROR on page {page} (offset={offset}): {e}", file=sys.stderr)
            break

        data = resp.json()
        page_bills = data.get("bills", [])
        all_bills.extend(page_bills)

        pagination = data.get("pagination", {})
        total = pagination.get("count", len(page_bills))
        offset += len(page_bills)

        print(f"  Page {page}: {len(page_bills)} bills (total so far: {len(all_bills)} / {total})")

        if offset >= total or len(page_bills) < PAGE_LIMIT:
            break

        page += 1
        time.sleep(REQUEST_PAUSE)

    return all_bills


def normalise_bill(raw):
    """Flatten a raw Congress.gov bill dict to the fields we need."""
    latest = raw.get("latestAction") or {}
    congress  = raw.get("congress", "")
    bill_type = raw.get("type", "")
    number    = raw.get("number", "")
    return {
        "bill_id":            f"{congress}-{bill_type}-{number}",
        "congress":           congress,
        "type":               bill_type,
        "number":             number,
        "title":              raw.get("title", ""),
        "update_date":        raw.get("updateDate", ""),
        "origin_chamber":     raw.get("originChamber", ""),
        "latest_action_date": latest.get("actionDate", ""),
        "latest_action":      latest.get("text", ""),
        "api_url":            raw.get("url", ""),
    }


def main():
    parser = argparse.ArgumentParser(description="Fetch land-related bills from Congress.gov")
    parser.add_argument(
        "--hours", type=int, default=720,
        help="Look back this many hours (default: 720 = 30 days for local testing)"
    )
    args = parser.parse_args()

    from_dt = datetime.now(timezone.utc) - timedelta(hours=args.hours)
    print(f"Fetching 119th Congress bills updated since "
          f"{from_dt.strftime('%Y-%m-%d %H:%M UTC')} ({args.hours}h lookback)")

    api_key = get_api_key()
    print("  API key loaded")

    session = requests.Session()
    session.headers["User-Agent"] = "land-map-pipeline/1.0 (github.com/jlessuk/land-map)"

    print("Fetching all bills in window...")
    raw_bills = fetch_all_bills(from_dt, api_key, session)
    print(f"  {len(raw_bills)} total bills retrieved")

    print(f"Filtering by title keywords ({len(TITLE_KEYWORDS)} keywords)...")
    seen_ids = {}
    for raw in raw_bills:
        norm = normalise_bill(raw)
        if norm["bill_id"] not in seen_ids and is_land_related(norm["title"]):
            seen_ids[norm["bill_id"]] = norm
    land_bills = list(seen_ids.values())

    # Sort by update date descending
    land_bills.sort(key=lambda b: b["update_date"], reverse=True)

    pct = 100 * len(land_bills) / len(raw_bills) if raw_bills else 0
    print(f"  {len(land_bills)} land-related bills ({pct:.1f}% of total)")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(land_bills, f, indent=2, ensure_ascii=False)

    kb = OUT_PATH.stat().st_size / 1024
    print(f"\nSaved -> {OUT_PATH}  ({kb:.1f} KB)")

    if not land_bills:
        print("WARNING: 0 land-related bills found.", file=sys.stderr)
        sys.exit(1)

    print(f"\nSample land-related bills ({min(8, len(land_bills))} of {len(land_bills)}):")
    for b in land_bills[:8]:
        print(f"  [{b['bill_id']}] {b['title'][:85]}")
        if b["latest_action"]:
            print(f"    {b['latest_action_date']}: {b['latest_action'][:70]}")


if __name__ == "__main__":
    main()
