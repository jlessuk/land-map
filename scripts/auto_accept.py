import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PENDING_PATH = ROOT / "data" / "pending-review.json"
REVIEWED_PATH = ROOT / "data" / "reviewed-matches.json"

def auto_accept():
    if not PENDING_PATH.exists():
        print("No pending matches.")
        return

    with open(PENDING_PATH, "r", encoding="utf-8") as f:
        pending = json.load(f)

    if REVIEWED_PATH.exists():
        with open(REVIEWED_PATH, "r", encoding="utf-8") as f:
            reviewed = json.load(f)
    else:
        reviewed = []

    # Keep track of existing bill_id + unit_nm pairs
    existing = set()
    for r in reviewed:
        existing.add((r["bill_id"], r["unit_nm"]))

    accepted_count = 0
    for bill in pending:
        # We only auto-accept bills that have exact matches
        for match in bill.get("matched_units", []):
            if match.get("match_type") == "exact":
                pair = (bill["bill_id"], match["unit_nm"])
                if pair not in existing:
                    # Construct the reviewed entry
                    entry = {
                        "bill_id": bill["bill_id"],
                        "bill_title": bill["title"],
                        "unit_nm": match["unit_nm"],
                        "agency": match["agency"],
                        "match_type": match["match_type"],
                        "confidence": match["confidence"],
                        "risk_level": bill["risk_level"],
                        "risk_label": bill["risk_label"],
                        "latest_action_date": bill["latest_action_date"],
                        "latest_action": bill["latest_action"],
                        "congress": bill["congress"],
                        "type": bill["type"],
                        "number": bill["number"],
                        "api_url": bill["api_url"],
                        "context": match["context"]
                    }
                    reviewed.append(entry)
                    existing.add(pair)
                    accepted_count += 1
                    print(f"Auto-accepted: {match['unit_nm']} (Risk Level {bill['risk_level']})")

    with open(REVIEWED_PATH, "w", encoding="utf-8") as f:
        json.dump(reviewed, f, indent=2, ensure_ascii=False)

    # Clear pending-review.json
    with open(PENDING_PATH, "w", encoding="utf-8") as f:
        json.dump([], f, indent=2)

    print(f"Auto-accepted {accepted_count} matches.")

if __name__ == "__main__":
    auto_accept()
