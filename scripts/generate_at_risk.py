#!/usr/bin/env python3
"""
generate_at_risk.py

Takes reviewed-matches.json, dissolves each matched unit's geometry from the
PAD-US GeoJSON (using morphological closing for complex BLM checkerboard units),
and writes the production public/data/at-risk.geojson.

Rules
-----
- If the same unit appears at multiple risk levels, keep the HIGHEST level only.
- Units not found in the PAD-US data are logged as warnings and skipped.
- Complex geometry (>30 polygon parts) gets morphological closing;
  simple geometry gets direct simplification. (Same logic as build_test_at_risk.py)

Usage:
    scripts/venv/Scripts/python.exe scripts/generate_at_risk.py
"""

import json
import sys
from pathlib import Path

import geopandas as gpd
import shapely
from shapely.validation import make_valid

ROOT = Path(__file__).resolve().parent.parent

# Use national GeoJSON if available; fall back to Wyoming for local dev.
# Build national with: scripts/gdb_to_geojson.py <national-zip> data/pad-us-national.geojson
_NATIONAL = ROOT / "data" / "pad-us-national.geojson"
_WYOMING  = ROOT / "data" / "pad-us-wy.geojson"
PADUS     = _NATIONAL if _NATIONAL.exists() else _WYOMING

MATCHES  = ROOT / "data" / "reviewed-matches.json"
OUT_PATH = ROOT / "public" / "data" / "at-risk.geojson"

# Same parameters as build_test_at_risk.py
COMPLEX_THRESHOLD = 30
FILL_BUFFER       = 1700
SHRINK_BACK       = 1200
COMPLEX_SIMPLIFY  = 800
SIMPLE_SIMPLIFY   = 200


# ── Geometry helpers (shared with build_test_at_risk.py) ─────────────────────

def repair_geoms(geoms):
    out = []
    for g in geoms:
        if g is None:
            continue
        if not g.is_valid:
            g = make_valid(g)
        if g is not None and not g.is_empty:
            out.append(g)
    return out


def safe_union(geoms):
    geoms = repair_geoms(geoms)
    if not geoms:
        return None
    try:
        return shapely.union_all(geoms)
    except Exception:
        result = geoms[0]
        for g in geoms[1:]:
            try:
                result = result.union(g)
            except Exception:
                pass
        return result


def dissolve_unit(gdf, unit_nm):
    rows = gdf[gdf["Unit_Nm"] == unit_nm]
    if rows.empty:
        return None, 0
    geom = safe_union(list(rows.geometry))
    if geom is None or geom.is_empty:
        return None, 0
    if not geom.is_valid:
        geom = make_valid(geom)
    n_parts = len(geom.geoms) if hasattr(geom, "geoms") else 1
    return geom, n_parts


def simplify_for_border(geom, n_parts):
    if n_parts <= COMPLEX_THRESHOLD:
        result = geom.simplify(SIMPLE_SIMPLIFY, preserve_topology=True)
        path = "simple"
    else:
        closed = geom.buffer(FILL_BUFFER)
        closed = closed.buffer(-SHRINK_BACK)
        if closed.is_empty:
            closed = geom.buffer(FILL_BUFFER)
        closed = closed.simplify(COMPLEX_SIMPLIFY, preserve_topology=True)
        result = closed
        path = "morphological-close"
    n_out = len(result.geoms) if hasattr(result, "geoms") else 1
    return result, path, n_out


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    for path, label in [(PADUS, "pad-us-wy.geojson"), (MATCHES, "reviewed-matches.json")]:
        if not path.exists():
            print(f"ERROR: {path} not found.", file=sys.stderr)
            sys.exit(1)

    matches = json.loads(MATCHES.read_text(encoding="utf-8"))
    print(f"Loaded {len(matches)} reviewed matches")

    # Deduplicate: if a unit appears at multiple risk levels, keep the highest
    best = {}
    for m in matches:
        unit = m["unit_nm"]
        if unit not in best or m["risk_level"] > best[unit]["risk_level"]:
            best[unit] = m

    if len(best) < len(matches):
        print(f"  Deduped to {len(best)} unique units (kept highest risk level per unit)")

    for unit, m in best.items():
        print(f"  {unit} -> Level {m['risk_level']} ({m['risk_label']})")

    print("\nLoading PAD-US Wyoming...")
    gdf = gpd.read_file(PADUS).to_crs("EPSG:32612")
    print(f"  {len(gdf):,} features")

    features = []
    not_found = []

    for unit_nm, m in best.items():
        print(f"  Dissolving '{unit_nm}'...")
        geom_utm, n_parts = dissolve_unit(gdf, unit_nm)

        if geom_utm is None:
            print(f"    WARNING: '{unit_nm}' not found in PAD-US data, skipping")
            not_found.append(unit_nm)
            continue

        geom_final, path, n_out = simplify_for_border(geom_utm, n_parts)
        print(f"    -> {n_parts} parts in, {n_out} out, path={path}, "
              f"level={m['risk_level']} ({m['risk_label']})")

        # Project to WGS84 for GeoJSON output
        geom_wgs = (
            gpd.GeoSeries([geom_final], crs="EPSG:32612")
            .to_crs("EPSG:4326")
            .iloc[0]
        )
        geom_json = json.loads(
            gpd.GeoSeries([geom_wgs]).to_json()
        )["features"][0]["geometry"]

        features.append({
            "type": "Feature",
            "properties": {
                "unit_nm":    unit_nm,
                "agency":     m["agency"],
                "risk_level": m["risk_level"],
                "risk_label": m["risk_label"],
                "bill_id":    m["bill_id"],
                "bill_title": m["bill_title"],
                "latest_action_date": m.get("latest_action_date", ""),
                "latest_action":      m.get("latest_action", ""),
            },
            "geometry": geom_json,
        })

    result = {"type": "FeatureCollection", "features": features}
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w") as f:
        json.dump(result, f, separators=(",", ":"))

    kb = OUT_PATH.stat().st_size / 1024
    print(f"\nSaved {len(features)} features -> {OUT_PATH} ({kb:.0f} KB)")

    if not_found:
        print(f"\nWARNING: {len(not_found)} unit(s) not found in Wyoming PAD-US data:")
        for u in not_found:
            print(f"  {u}")
        print("  These may be in other states. Expand PAD-US data coverage to include them.")


if __name__ == "__main__":
    main()
