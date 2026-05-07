#!/usr/bin/env python3
"""
review_at_risk.py

CLI tool that steps through data/pending-review.json, shows each match with
context and risk level, and lets you accept or reject it.

Accepted entries are written to data/reviewed-matches.json.
Rejected entries are written to data/false-positives.json (kept for analysis).
Entries already reviewed are skipped (idempotent — safe to re-run).

Usage:
    scripts/venv/Scripts/python.exe scripts/review_at_risk.py

Controls at each prompt:
    a  / y   Accept — add this match to reviewed-matches.json
    r  / n   Reject — add to false-positives.json
    s        Skip — leave as pending (don't touch this entry today)
    q        Quit and save progress
    ?        Show the full bill context again
"""

import json
import sys
from pathlib import Path

ROOT          = Path(__file__).resolve().parent.parent
REVIEW_PATH   = ROOT / "data" / "pending-review.json"
ACCEPTED_PATH = ROOT / "data" / "reviewed-matches.json"
REJECTED_PATH = ROOT / "data" / "false-positives.json"

RISK_COLORS = {
    1: "\033[33m",   # amber — Watch
    2: "\033[33m",   # amber — Elevated
    3: "\033[91m",   # orange — High
    4: "\033[31m",   # red-orange — Critical
    5: "\033[31m",   # red — Active
}
RESET  = "\033[0m"
BOLD   = "\033[1m"
DIM    = "\033[2m"
GREEN  = "\033[32m"
RED    = "\033[31m"
YELLOW = "\033[33m"


def load_json(path: Path) -> list:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return []


def save_json(path: Path, data: list):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def already_reviewed(bill_id: str, unit_nm: str,
                     accepted: list, rejected: list) -> bool:
    for entry in accepted + rejected:
        if entry.get("bill_id") == bill_id and entry.get("unit_nm") == unit_nm:
            return True
    return False


def print_header(entry: dict, match: dict, idx: int, total: int):
    level = entry.get("risk_level", "?")
    label = entry.get("risk_label", "")
    color = RISK_COLORS.get(level, "")
    plss_note = "  [+ PLSS coordinates present]" if entry.get("has_plss") else ""

    print()
    print("-" * 70)
    print(f"{BOLD}[{idx}/{total}]  {entry['bill_id']}{RESET}")
    print(f"  {BOLD}{entry['title'][:72]}{RESET}")
    print(f"  {DIM}Latest action ({entry['latest_action_date']}): "
          f"{entry['latest_action'][:68]}{RESET}")
    print(f"  Risk: {color}{BOLD}Level {level} — {label}{RESET}{plss_note}")
    print()
    print(f"  Unit match:  {BOLD}{match['unit_nm']}{RESET}  "
          f"({match['agency']}, {match['match_type']}, "
          f"confidence={match['confidence']})")
    print()
    print(f"  Context:")
    # Word-wrap the context at 66 chars
    context = match["context"]
    words = context.split()
    line = "    "
    for word in words:
        if len(line) + len(word) + 1 > 70:
            print(line)
            line = "    " + word + " "
        else:
            line += word + " "
    if line.strip():
        print(line)
    print()
    print(f"  {DIM}Bill URL: https://www.congress.gov/bill/"
          f"{entry['congress']}/{entry['type'].lower()}/{entry['number']}{RESET}")


def prompt(label: str) -> str:
    try:
        return input(label).strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return "q"


def main():
    for path, label in [(REVIEW_PATH, "pending-review.json")]:
        if not path.exists():
            print(f"ERROR: {path} not found. Run match_bills.py and classify_risk.py first.",
                  file=sys.stderr)
            sys.exit(1)

    pending  = load_json(REVIEW_PATH)
    accepted = load_json(ACCEPTED_PATH)
    rejected = load_json(REJECTED_PATH)

    # Count reviewable items (unit matches only — PLSS-only entries handled separately)
    reviewable = []
    for entry in pending:
        for match in entry.get("matched_units", []):
            if not already_reviewed(entry["bill_id"], match["unit_nm"], accepted, rejected):
                reviewable.append((entry, match))

    plss_only = [e for e in pending
                 if e.get("has_plss") and not e.get("matched_units")]

    print(f"\n{BOLD}=== Land Map — At-Risk Review ==={RESET}")
    print(f"  {len(reviewable)} unit match(es) to review")
    print(f"  {len(plss_only)} PLSS-only entries (flagged, skip for now)")
    print(f"  {len(accepted)} previously accepted")
    print(f"  {len(rejected)} previously rejected")

    if not reviewable:
        print("\nNothing to review. All pending matches have already been processed.")
        return

    print(f"\n  Controls: {GREEN}a/y{RESET}=accept  {RED}r/n{RESET}=reject  "
          f"s=skip  q=quit  ?=context\n")

    new_accepted = 0
    new_rejected = 0

    for i, (entry, match) in enumerate(reviewable, 1):
        print_header(entry, match, i, len(reviewable))

        while True:
            choice = prompt("  Accept, Reject, Skip, Quit? [a/r/s/q/?] ")

            if choice in ("a", "y"):
                accepted.append({
                    "bill_id":     entry["bill_id"],
                    "bill_title":  entry["title"],
                    "unit_nm":     match["unit_nm"],
                    "agency":      match["agency"],
                    "match_type":  match["match_type"],
                    "confidence":  match["confidence"],
                    "risk_level":  entry.get("risk_level", 1),
                    "risk_label":  entry.get("risk_label", "Watch"),
                    "latest_action_date": entry.get("latest_action_date", ""),
                    "latest_action":      entry.get("latest_action", ""),
                    "congress":    entry.get("congress", ""),
                    "type":        entry.get("type", ""),
                    "number":      entry.get("number", ""),
                    "api_url":     entry.get("api_url", ""),
                    "context":     match["context"],
                })
                print(f"  {GREEN}Accepted.{RESET}")
                new_accepted += 1
                break

            elif choice in ("r", "n"):
                rejected.append({
                    "bill_id":  entry["bill_id"],
                    "unit_nm":  match["unit_nm"],
                    "reason":   "human-rejected",
                })
                print(f"  {RED}Rejected.{RESET}")
                new_rejected += 1
                break

            elif choice == "s":
                print(f"  {YELLOW}Skipped.{RESET}")
                break

            elif choice == "q":
                print(f"\n{BOLD}Quitting. Saving progress...{RESET}")
                save_json(ACCEPTED_PATH, accepted)
                save_json(REJECTED_PATH, rejected)
                print(f"  Accepted: {len(accepted)} total ({new_accepted} new)")
                print(f"  Rejected: {len(rejected)} total ({new_rejected} new)")
                return

            elif choice == "?":
                print_header(entry, match, i, len(reviewable))

            else:
                print("  Type a, r, s, q, or ? then Enter.")

    # Save after completing all reviews
    save_json(ACCEPTED_PATH, accepted)
    save_json(REJECTED_PATH, rejected)

    print(f"\n{BOLD}Review complete!{RESET}")
    print(f"  New accepted: {new_accepted}")
    print(f"  New rejected: {new_rejected}")
    print(f"  Accepted total: {len(accepted)}  ->  {ACCEPTED_PATH}")
    print(f"  Rejected total: {len(rejected)}  ->  {REJECTED_PATH}")

    if plss_only:
        print(f"\n{YELLOW}Note:{RESET} {len(plss_only)} PLSS-only entries still need manual "
              f"unit identification before they can be accepted.")
        for e in plss_only:
            print(f"  [{e['bill_id']}] {e['title'][:65]}")


if __name__ == "__main__":
    main()
