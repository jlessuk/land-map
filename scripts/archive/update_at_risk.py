#!/usr/bin/env python3
"""
update_at_risk.py

Merges one or more risk-level GeoJSON files into public/data/at-risk.geojson.
Replaces all existing features for a given risk_level, leaving other levels intact.

Usage
-----
    # Replace Baseline features with freshly built disposal layer:
    scripts/venv/Scripts/python.exe scripts/update_at_risk.py data/baseline-disposal-wy.geojson

    # Overwrite multiple levels at once:
    scripts/venv/Scripts/python.exe scripts/update_at_risk.py \\
        data/baseline-disposal-wy.geojson \\
        data/legislation-risk-wy.geojson

Each input file must be a valid GeoJSON FeatureCollection where every feature's
`properties.risk_level` identifies which level it belongs to.
"""

import json
import sys
from pathlib import Path

ROOT        = Path(__file__).resolve().parent.parent
AT_RISK_OUT = ROOT / "public" / "data" / "at-risk.geojson"


def load_geojson(path: Path) -> list:
    with open(path) as f:
        fc = json.load(f)
    if fc.get("type") != "FeatureCollection":
        raise ValueError(f"{path}: expected a FeatureCollection, got {fc.get('type')}")
    return fc["features"]


def main():
    if len(sys.argv) < 2:
        print("Usage: update_at_risk.py <input.geojson> [input2.geojson …]")
        sys.exit(1)

    input_paths = [Path(p) for p in sys.argv[1:]]
    for p in input_paths:
        if not p.exists():
            print(f"ERROR: {p} not found", file=sys.stderr)
            sys.exit(1)

    # ── Load incoming features ────────────────────────────────────────────────
    incoming = []
    for p in input_paths:
        feats = load_geojson(p)
        incoming.extend(feats)
        print(f"  Loaded {len(feats):,} features from {p.name}")

    # Determine which risk_levels are being replaced
    incoming_levels = {str(f["properties"].get("risk_level", "")) for f in incoming}
    print(f"  Replacing levels: {sorted(incoming_levels)}")

    # ── Load existing at-risk.geojson ─────────────────────────────────────────
    existing_features = []
    if AT_RISK_OUT.exists():
        existing_features = load_geojson(AT_RISK_OUT)
        print(f"  Existing at-risk.geojson: {len(existing_features)} features")

    # ── Keep features NOT being replaced, add all incoming ───────────────────
    kept = [
        f for f in existing_features
        if str(f["properties"].get("risk_level", "")) not in incoming_levels
    ]
    merged = kept + incoming
    print(f"  After merge: {len(kept)} kept + {len(incoming)} new = {len(merged)} total")

    # ── Save ──────────────────────────────────────────────────────────────────
    result = {"type": "FeatureCollection", "features": merged}
    with open(AT_RISK_OUT, "w") as fh:
        json.dump(result, fh, separators=(",", ":"))

    file_kb = AT_RISK_OUT.stat().st_size / 1024
    print(f"Saved -> {AT_RISK_OUT}  ({file_kb:.0f} KB)")


if __name__ == "__main__":
    main()
