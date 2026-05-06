#!/usr/bin/env python3
"""
classify_risk.py

Reads data/pending-review.json (output of match_bills.py), assigns a risk level
(1–5) to each entry based on its legislative status, and writes the annotated
result back in-place.

Risk levels
-----------
1  Watch       Introduced, referred to committee
2  Elevated    Passed committee / reported / placed on calendar
3  High        Passed one chamber
4  Critical    Enrolled (both chambers) / presented to President
5  Active      Enacted / signed into law

Escalation rules (applied after base level)
--------------------------------------------
+ CRA joint resolutions start at level 2 minimum (expedited procedure)
+ Placed on floor calendar           → escalate +1 if currently level 1
+ Companion in other chamber         → escalate +1 (detected by same unit in
                                       both an H and S bill)
+ Rider on must-pass legislation     → escalate to minimum level 3
  (must-pass signals: "appropriations", "continuing resolution",
   "NDAA", "debt limit", "omnibus", "budget reconciliation")

Usage:
    scripts/venv/Scripts/python.exe scripts/classify_risk.py

Input:  data/pending-review.json
Output: data/pending-review.json (annotated in-place; adds risk_level + risk_label)
"""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT       = Path(__file__).resolve().parent.parent
REVIEW_PATH = ROOT / "data" / "pending-review.json"

RISK_LABELS = {
    1: "Watch",
    2: "Elevated",
    3: "High",
    4: "Critical",
    5: "Active",
}

# Keywords in latest_action text → base risk level
# Checked in order; first match wins.
ACTION_RULES = [
    # Level 5 — Enacted
    (5, [
        r"became public law",
        r"signed by the president",
        r"approved by the president",
    ]),
    # Level 4 — Enrolled / Presented
    (4, [
        r"enrolled bill",
        r"presented to the president",
        r"message on senate action",   # sometimes used for enrollment notification
    ]),
    # Level 3 — Passed one chamber
    (3, [
        r"passed (the )?(house|senate)",
        r"passed/agreed to in (house|senate)",
        r"agreed to in (house|senate)",
        r"held at the desk",            # received from other chamber, held pending
        r"received in the senate",
        r"received in the house",
        r"message on house action sent",
    ]),
    # Level 2 — Committee reported / on calendar
    (2, [
        r"ordered to be reported",
        r"reported by",
        r"placed on (the )?(senate|house|union|legislative) calendar",
        r"calendar no\.",
        r"reported with( an)? amendment",
        r"favorably reported",
        r"motion to proceed agreed to",
        r"cloture invoked",
    ]),
    # Level 1 — Introduced / referred (fallback)
    (1, [
        r"referred to",
        r"read (twice|the first time)",
        r"introduced",
    ]),
]

# Bill types that are Congressional Review Act resolutions — expedited
# procedure means "placed on calendar" is closer to floor action, so
# these start at level 2 minimum.
CRA_TYPES = {"SJRES", "HJRES", "SRES", "HRES"}

# Keywords in title suggesting rider attachment to must-pass legislation
MUST_PASS_SIGNALS = [
    "appropriation",
    "continuing resolution",
    "national defense authorization",
    "ndaa",
    "debt limit",
    "debt ceiling",
    "omnibus",
    "budget reconciliation",
]


def base_risk_level(action_text: str) -> int:
    """Map latest_action text to a base risk level 1–5."""
    text = action_text.lower()
    for level, patterns in ACTION_RULES:
        for pat in patterns:
            if re.search(pat, text):
                return level
    # If no rule matched, treat as introduced (level 1)
    return 1


def is_cra(bill_type: str) -> bool:
    return bill_type.upper() in CRA_TYPES


def has_must_pass_rider(title: str) -> bool:
    t = title.lower()
    return any(sig in t for sig in MUST_PASS_SIGNALS)


def classify(entry: dict, companion_units: set) -> dict:
    """
    Assign risk_level and risk_label to a pending-review entry.
    companion_units: set of unit_nm strings that also appear in a bill
                     from the *other* chamber (for companion bill detection).
    """
    action  = entry.get("latest_action", "")
    b_type  = entry.get("type", "")
    title   = entry.get("title", "")

    level = base_risk_level(action)

    # CRA escalation: minimum level 2
    if is_cra(b_type) and level < 2:
        level = 2

    # Calendar placement escalation: if currently level 1, bump to 2
    if level == 1 and re.search(r"calendar", action, re.IGNORECASE):
        level = 2

    # Must-pass rider: minimum level 3
    if has_must_pass_rider(title) and level < 3:
        level = 3

    # Companion bill: same units appear in both chambers
    unit_names = {m["unit_nm"] for m in entry.get("matched_units", [])}
    if unit_names & companion_units:
        level = min(5, level + 1)

    entry["risk_level"] = level
    entry["risk_label"] = RISK_LABELS.get(level, str(level))
    return entry


def find_companion_units(entries: list) -> set:
    """
    Return the set of unit_nm values that appear in bills from BOTH chambers
    (House + Senate or vice versa), indicating companion legislation.
    """
    by_unit = defaultdict(set)
    for entry in entries:
        bill_type = entry.get("type", "").upper()
        # Classify chamber by bill type prefix
        if bill_type.startswith("H"):
            chamber = "H"
        elif bill_type.startswith("S"):
            chamber = "S"
        else:
            continue
        for m in entry.get("matched_units", []):
            by_unit[m["unit_nm"]].add(chamber)

    return {unit for unit, chambers in by_unit.items() if len(chambers) > 1}


def main():
    if not REVIEW_PATH.exists():
        print(f"ERROR: {REVIEW_PATH} not found. Run match_bills.py first.", file=sys.stderr)
        sys.exit(1)

    entries = json.loads(REVIEW_PATH.read_text(encoding="utf-8"))
    print(f"Loaded {len(entries)} entries from pending-review.json")

    # Detect companion pairs before classifying
    companion_units = find_companion_units(entries)
    if companion_units:
        print(f"  Companion units detected (appear in both chambers): "
              + ", ".join(sorted(companion_units)))

    for entry in entries:
        classify(entry, companion_units)

    # Print summary
    by_level = defaultdict(list)
    for entry in entries:
        by_level[entry["risk_level"]].append(entry)

    print("\nRisk level summary:")
    for level in sorted(by_level):
        label = RISK_LABELS.get(level, str(level))
        print(f"  Level {level} ({label}): {len(by_level[level])} bill(s)")
        for entry in by_level[level]:
            units = [m["unit_nm"] for m in entry.get("matched_units", [])]
            plss  = " + PLSS" if entry.get("has_plss") else ""
            print(f"    [{entry['bill_id']}] {entry['title'][:60]}")
            if units:
                print(f"      units: {', '.join(units)}")
            if entry.get("has_plss") and not units:
                print(f"      PLSS only (needs manual unit identification)")
            print(f"      action: {entry['latest_action'][:70]}")

    # Write back in-place
    with open(REVIEW_PATH, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2, ensure_ascii=False)
    print(f"\nAnnotated {len(entries)} entries -> {REVIEW_PATH}")


if __name__ == "__main__":
    main()
