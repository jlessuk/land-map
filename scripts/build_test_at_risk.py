#!/usr/bin/env python3
"""
build_test_at_risk.py

Populates public/data/at-risk.geojson with real PAD-US unit geometries
for visually testing all risk border styles.  Run any time you want to
reset the test data.  NOT for production use.

Strategy
--------
Simple / contiguous units (parks, forests):
    Direct dissolve + light simplification.  Borders look great.

Complex checkerboard units (BLM field offices):
    Morphological closing — buffer outward by one section width (~1.5 km)
    to fill gaps between parcels, union into one blob, then buffer back
    slightly and simplify.  Produces a single clean outer boundary instead
    of tracing every internal checkerboard edge.

The script auto-detects which path to use based on part count after the
initial dissolve.

Usage:
    scripts/venv/Scripts/python.exe scripts/build_test_at_risk.py
"""

import json, sys
from pathlib import Path
import geopandas as gpd
import shapely
from shapely.validation import make_valid

ROOT    = Path(__file__).resolve().parent.parent
PADUS   = ROOT / "data" / "pad-us-wy.geojson"
AT_RISK = ROOT / "public" / "data" / "at-risk.geojson"

TEST_UNITS = [
    ("1",               "Yellowstone National Park"),   # NPS  — 1 clean polygon
    ("2",               "Bighorn National Forest"),      # USFS — 3 parts
    ("3",               "Teton National Forest"),        # USFS — 11 parts
    ("4",               "Rock Springs Field Office"),    # BLM  — heavy checkerboard
    ("5",               "Rawlins Field Office"),         # BLM  — heavy checkerboard
    ("Administrative",  "National Elk Refuge"),          # FWS  — simple shape
]

# Part-count threshold above which we switch to the morphological closing path
COMPLEX_THRESHOLD = 30

# Morphological closing parameters (metres, UTM)
# One public-land section = 1 mile = ~1609 m.  Buffer slightly more than
# one section gap so alternating-section checkerboards fully merge.
FILL_BUFFER  = 1700   # outward: fills section-sized gaps
SHRINK_BACK  = 1200   # inward: pulls back most of the expansion
COMPLEX_SIMPLIFY = 800

# Simple-unit simplification (metres)
SIMPLE_SIMPLIFY = 200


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
    """
    Choose simple dissolve or morphological closing based on complexity.
    All input/output geometry is in UTM (metres).
    """
    if n_parts <= COMPLEX_THRESHOLD:
        # Simple path — direct simplification
        result = geom.simplify(SIMPLE_SIMPLIFY, preserve_topology=True)
        path = "simple"
    else:
        # Complex path — morphological closing
        # 1. Buffer outward to fill gaps between checkerboard parcels
        closed = geom.buffer(FILL_BUFFER)
        # 2. Buffer back to approximately original extent
        closed = closed.buffer(-SHRINK_BACK)
        if closed.is_empty:
            closed = geom.buffer(FILL_BUFFER)   # fall back if shrink was too aggressive
        # 3. Simplify the now-smooth outline
        closed = closed.simplify(COMPLEX_SIMPLIFY, preserve_topology=True)
        result = closed
        path = "morphological-close"

    n_out = len(result.geoms) if hasattr(result, "geoms") else 1
    return result, path, n_out

def main():
    if not PADUS.exists():
        print(f"ERROR: {PADUS} not found", file=sys.stderr)
        sys.exit(1)

    print("Loading PAD-US Wyoming...")
    gdf = gpd.read_file(PADUS).to_crs("EPSG:32612")
    print(f"  {len(gdf):,} features")

    features = []
    for risk_level, unit_nm in TEST_UNITS:
        print(f"  Dissolving '{unit_nm}'...")
        geom_utm, n_parts = dissolve_unit(gdf, unit_nm)
        if geom_utm is None:
            print(f"    WARNING: '{unit_nm}' not found, skipping")
            continue

        # Simplify — simple dissolve for clean units, morphological closing for BLM checkerboard
        geom_final, path, n_out = simplify_for_border(geom_utm, n_parts)
        print(f"    -> {n_parts} parts in, {n_out} parts out, path={path}, risk_level={risk_level}")

        # Project back to WGS84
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
                "risk_level": risk_level,
                "risk_label": str(risk_level),
            },
            "geometry": geom_json,
        })

    result = {"type": "FeatureCollection", "features": features}
    with open(AT_RISK, "w") as f:
        json.dump(result, f, separators=(",", ":"))

    kb = AT_RISK.stat().st_size / 1024
    print(f"\nSaved {len(features)} features -> {AT_RISK} ({kb:.0f} KB)")

if __name__ == "__main__":
    main()
