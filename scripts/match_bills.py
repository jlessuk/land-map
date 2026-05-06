#!/usr/bin/env python3
"""
match_bills.py

For each bill in data/bills-raw.json:
  1. Fetch bill detail from Congress.gov API (policy area, subjects, text URL)
  2. Fetch full bill text (XML format, latest version)
  3. Strip XML tags to get searchable plain text
  4. Search for PAD-US unit names from data/unit-name-index.json
  5. Flag bills with PLSS land descriptions (township/range/section)

Writes data/pending-review.json — the queue for the human review step (2.7).

Match types
-----------
exact:  The unit name appears verbatim in the bill text (case-insensitive).
fuzzy:  The name matches after normalising hyphens and punctuation.
        Flags for human review rather than auto-accepting.
plss:   No name match but the bill contains PLSS coordinate patterns
        (e.g. "T. 27 N., R. 78 W.").  Always flagged for manual review.

Usage:
    scripts/venv/Scripts/python.exe scripts/match_bills.py
"""

import json
import os
import re
import sys
import time
from pathlib import Path

import requests

ROOT          = Path(__file__).resolve().parent.parent
BILLS_PATH    = ROOT / "data" / "bills-raw.json"
INDEX_PATH    = ROOT / "data" / "unit-name-index.json"
OUT_PATH      = ROOT / "data" / "pending-review.json"

API_BASE      = "https://api.congress.gov/v3"
REQUEST_PAUSE = 0.25   # seconds between API calls

# Minimum unit name length to bother searching for (avoids matching short
# common words like "Park" that appear in unrelated contexts)
MIN_NAME_LEN = 10

# Only match units managed by these agencies. Skips CITY, NGO, OTHS, TRIB,
# NRCS, REG etc. which produce too many false positives.
FOCUS_AGENCIES = {"BLM", "USFS", "NPS", "FWS", "USBR", "DOD"}

# Characters of surrounding text to include as match context
CONTEXT_CHARS = 120

# Regex for PLSS land descriptions: T. 27 N., R. 78 W.  or  Sec. 14, T5N, R90W
PLSS_PATTERN = re.compile(
    r'\b[Tt]\.?\s*\d+\s*[NSns]\.?,?\s*[Rr]\.?\s*\d+\s*[EWew]\.?'
    r'|[Ss]ec(?:tion)?\.?\s*\d+,?\s*[Tt]\.?\s*\d+\s*[NSns]',
    re.IGNORECASE
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_api_key():
    key = os.environ.get("CONGRESS_API_KEY")
    if key:
        return key
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line.startswith("CONGRESS_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    print("ERROR: CONGRESS_API_KEY not found. Add it to .env.", file=sys.stderr)
    sys.exit(1)


def api_get(url, api_key, session, params=None):
    """GET from Congress.gov API with the key; return parsed JSON or None."""
    p = {"api_key": api_key, "format": "json"}
    if params:
        p.update(params)
    try:
        r = session.get(url, params=p, timeout=20)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        print(f"    WARN: API error {url}: {e}", file=sys.stderr)
        return None


def fetch_text_url(bill, api_key, session):
    """
    Fetch the bill's text versions list and return the URL of the latest
    XML version, or None if no text is available.
    """
    detail = api_get(bill["api_url"], api_key, session)
    if not detail:
        return None
    time.sleep(REQUEST_PAUSE)

    tv_info = detail.get("bill", {}).get("textVersions", {})
    if not tv_info or tv_info.get("count", 0) == 0:
        return None

    tv_url = tv_info.get("url")
    if not tv_url:
        return None

    tv_data = api_get(tv_url, api_key, session)
    if not tv_data:
        return None
    time.sleep(REQUEST_PAUSE)

    versions = tv_data.get("textVersions", [])
    if not versions:
        return None

    # Pick the most recent version (first in the list, sorted by date desc)
    latest = versions[0]
    formats = latest.get("formats", [])
    # Prefer XML (easiest to strip tags); fall back to plain text
    for fmt in formats:
        if "XML" in fmt.get("type", "").upper():
            return fmt["url"]
    for fmt in formats:
        if "Text" in fmt.get("type", ""):
            return fmt["url"]
    return None


def fetch_text(url, session):
    """Fetch bill text, strip XML/HTML tags, return plain text string."""
    try:
        r = session.get(url, timeout=30)
        r.raise_for_status()
    except requests.RequestException as e:
        print(f"    WARN: text fetch error {url}: {e}", file=sys.stderr)
        return None

    raw = r.text
    # Strip XML/HTML tags
    text = re.sub(r'<[^>]+>', ' ', raw)
    # Collapse whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def normalise(s):
    """Normalise a string for fuzzy matching: lowercase, collapse punctuation."""
    return re.sub(r'[\s\-–—]+', ' ', s.lower()).strip()


def find_matches(text, unit_index):
    """
    Search bill text for PAD-US unit names.
    Returns list of match dicts: {unit_nm, agency, match_type, context}
    """
    text_lower = text.lower()
    text_norm  = normalise(text)

    matches = []
    seen = set()

    for unit_nm, meta in unit_index.items():
        if len(unit_nm) < MIN_NAME_LEN:
            continue
        if meta.get("agency") not in FOCUS_AGENCIES:
            continue

        # --- Exact match ---
        pos = text_lower.find(unit_nm.lower())
        if pos != -1 and unit_nm not in seen:
            start = max(0, pos - CONTEXT_CHARS)
            end   = min(len(text), pos + len(unit_nm) + CONTEXT_CHARS)
            context = "..." + text[start:end].strip() + "..."
            matches.append({
                "unit_nm":    unit_nm,
                "agency":     meta["agency"],
                "match_type": "exact",
                "confidence": 1.0,
                "context":    context,
            })
            seen.add(unit_nm)
            continue

        # --- Fuzzy match (normalised punctuation) ---
        norm_nm = normalise(unit_nm)
        if len(norm_nm) < MIN_NAME_LEN:
            continue
        pos_norm = text_norm.find(norm_nm)
        if pos_norm != -1 and unit_nm not in seen:
            start = max(0, pos_norm - CONTEXT_CHARS)
            end   = min(len(text), pos_norm + len(norm_nm) + CONTEXT_CHARS)
            context = "..." + text[start:end].strip() + "..."
            matches.append({
                "unit_nm":    unit_nm,
                "agency":     meta["agency"],
                "match_type": "fuzzy",
                "confidence": 0.8,
                "context":    context,
            })
            seen.add(unit_nm)

    return matches


def main():
    for path, label in [(BILLS_PATH, "bills-raw.json"), (INDEX_PATH, "unit-name-index.json")]:
        if not path.exists():
            print(f"ERROR: {path} not found. Run previous pipeline steps first.", file=sys.stderr)
            sys.exit(1)

    bills     = json.loads(BILLS_PATH.read_text(encoding="utf-8"))
    unit_index = json.loads(INDEX_PATH.read_text(encoding="utf-8"))

    print(f"Loaded {len(bills)} bills, {len(unit_index):,} unit names")
    print(f"Min name length: {MIN_NAME_LEN} chars  |  Context window: {CONTEXT_CHARS} chars")

    api_key = get_api_key()
    session = requests.Session()
    session.headers["User-Agent"] = "land-map-pipeline/1.0 (github.com/jlessuk/land-map)"

    results = []
    no_text = 0
    no_match = 0

    for i, bill in enumerate(bills):
        print(f"\n[{i+1}/{len(bills)}] {bill['bill_id']}  {bill['title'][:65]}")

        # --- Step 1: get XML text URL ---
        text_url = fetch_text_url(bill, api_key, session)
        if not text_url:
            print(f"  -> no text available, skipping")
            no_text += 1
            continue

        # --- Step 2: fetch and clean text ---
        text = fetch_text(text_url, session)
        if not text:
            print(f"  -> text fetch failed, skipping")
            no_text += 1
            continue

        time.sleep(REQUEST_PAUSE)
        print(f"  -> text: {len(text):,} chars from {text_url.split('/')[-1]}")

        # --- Step 3: name match ---
        matches = find_matches(text, unit_index)

        # --- Step 4: PLSS detection ---
        plss_hits = PLSS_PATTERN.findall(text)
        has_plss  = len(plss_hits) > 0

        if matches:
            print(f"  -> {len(matches)} unit match(es): "
                  + ", ".join(f"{m['unit_nm']} ({m['match_type']})" for m in matches[:4])
                  + (" ..." if len(matches) > 4 else ""))
        elif has_plss:
            print(f"  -> 0 name matches but PLSS detected ({len(plss_hits)} pattern(s))")
        else:
            print(f"  -> 0 matches, no PLSS")
            no_match += 1

        if matches or has_plss:
            results.append({
                "bill_id":       bill["bill_id"],
                "congress":      bill["congress"],
                "type":          bill["type"],
                "number":        bill["number"],
                "title":         bill["title"],
                "update_date":   bill["update_date"],
                "latest_action_date": bill["latest_action_date"],
                "latest_action": bill["latest_action"],
                "api_url":       bill["api_url"],
                "text_url":      text_url,
                "matched_units": matches,
                "has_plss":      has_plss,
                "plss_samples":  plss_hits[:5] if has_plss else [],
                "review_status": "pending",
            })

    print(f"\n--- Summary ---")
    print(f"  {len(bills)} bills processed")
    print(f"  {no_text} had no text available")
    print(f"  {no_match} had text but 0 matches")
    print(f"  {len(results)} written to pending-review.json")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    kb = OUT_PATH.stat().st_size / 1024
    print(f"Saved -> {OUT_PATH}  ({kb:.1f} KB)")


if __name__ == "__main__":
    main()
