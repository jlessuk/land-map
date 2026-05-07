#!/usr/bin/env python3
"""
build_baseline_disposal.py

Identifies BLM land in Wyoming that has no NLCS protective overlay designation,
treating those areas as disposal-eligible ("Baseline" risk level).

Methodology
-----------
1. Load PAD-US Wyoming GeoJSON (already in data/)
2. Extract BLM Fee polygons and group by Unit_Nm
3. Extract all NLCS-protective Designation polygons (Wilderness, WSAs, Monuments, etc.)
4. Union the protective layer into a single geometry
5. Subtract the protections from each BLM unit's geometry
6. Simplify output polygons and project back to WGS84
7. Save to data/baseline-disposal-wy.geojson

Runs in the project venv:
    scripts/venv/Scripts/python.exe scripts/build_baseline_disposal.py
"""

import json
import sys
import time
from pathlib import Path

import geopandas as gpd
import shapely
from shapely.validation import make_valid

ROOT      = Path(__file__).resolve().parent.parent
PADUS     = ROOT / "data" / "pad-us-wy.geojson"
OUT_PATH  = ROOT / "data" / "baseline-disposal-wy.geojson"

# Des_Tp codes that indicate NLCS protective designations.
# BLM land overlapping any of these is NOT disposal-eligible.
PROTECTIVE_CODES = {
    "WA",    # Wilderness Area
    "WSA",   # Wilderness Study Area
    "NM",    # National Monument
    "NCA",   # National Conservation Area
    "NRA",   # National Recreation Area
    "WSR",   # Wild and Scenic River
    "RNA",   # Research Natural Area
    "ACEC",  # Area of Critical Environmental Concern
    "SRMA",  # Special Recreation Management Area (BLM)
    "NWR",   # National Wildlife Refuge
    "NG",    # National Grassland
    "NP",    # National Park
    "NPS",   # National Preserve
    "NHS",   # National Historic Site
    "NHP",   # National Historical Park
    "HCA",   # Habitat Conservation Area
}

# UTM Zone 12N — best projected CRS for Wyoming spatial operations
UTM_CRS  = "EPSG:32612"
WGS84    = "EPSG:4326"

# Minimum disposal-eligible area to include (sq meters in UTM).
# ~10 km² — filters small slivers; still shows most meaningful parcels.
MIN_AREA_M2 = 10_000_000

# Minimum area for each sub-polygon part in a MultiPolygon (sq meters).
# Drops tiny disconnected slivers that inflate file size.
MIN_PART_M2 = 2_000_000


def fix_geom(g):
    """Return a valid geometry using make_valid, falling back to buffer(0)."""
    if g is None:
        return None
    if not g.is_valid:
        try:
            g = make_valid(g)
        except Exception:
            g = g.buffer(0)
    return g if (g is not None and g.is_valid and not g.is_empty) else None


def safe_union(geoms):
    """Union a sequence of geometries, repairing each one first."""
    repaired = [fix_geom(g) for g in geoms]
    repaired = [g for g in repaired if g is not None]
    if not repaired:
        return None
    try:
        return shapely.union_all(repaired)
    except Exception:
        # Last resort: union one at a time
        result = repaired[0]
        for g in repaired[1:]:
            try:
                result = result.union(g)
            except Exception:
                pass
        return result


def main():
    if not PADUS.exists():
        print(f"ERROR: {PADUS} not found. Run gdb_to_geojson.py first.", file=sys.stderr)
        sys.exit(1)

    # ── 1. Load ──────────────────────────────────────────────────────────────
    print("Loading PAD-US Wyoming…")
    t0 = time.time()
    gdf = gpd.read_file(PADUS)
    print(f"  {len(gdf):,} features loaded in {time.time()-t0:.1f}s")

    # Reproject once — all operations in UTM for accuracy
    gdf = gdf.to_crs(UTM_CRS)

    # ── 2. Split into BLM Fee and Protective layers ───────────────────────────
    blm_fee   = gdf[
        (gdf["Mang_Name"] == "BLM") &
        (gdf["Category"] == "Fee") &
        (gdf["GIS_Acres"] > 100)          # skip zero-acre out-of-state slivers
    ].copy()
    protected = gdf[gdf["Des_Tp"].isin(PROTECTIVE_CODES)].copy()

    print(f"  BLM Fee polygons:         {len(blm_fee):,}")
    print(f"  Protective designations:  {len(protected):,}")

    if blm_fee.empty:
        print("ERROR: No BLM Fee polygons found.", file=sys.stderr)
        sys.exit(1)

    # ── 3. Union all protective areas into one geometry ───────────────────────
    print("Building protective union (may take ~30s)…")
    t1 = time.time()
    protected["geometry"] = protected["geometry"].map(fix_geom)
    protected = protected[protected["geometry"].notna()]
    prot_union = safe_union(protected.geometry.tolist())
    print(f"  Done in {time.time()-t1:.1f}s")

    # ── 4. Compute disposal-eligible area for each BLM unit ───────────────────
    print("Computing disposal-eligible areas by unit…")
    features   = []
    skipped    = 0
    unit_groups = list(blm_fee.groupby("Unit_Nm"))
    total       = len(unit_groups)

    for i, (unit_nm, grp) in enumerate(unit_groups):
        if i % 50 == 0:
            print(f"  {i}/{total}  ({skipped} skipped so far)")

        # Merge all polygons for this unit
        unit_geom = safe_union(grp.geometry.tolist())
        if unit_geom is None or unit_geom.is_empty:
            skipped += 1
            continue

        # Subtract protective areas
        try:
            disposal = unit_geom.difference(prot_union)
        except Exception as e:
            print(f"  WARN: difference failed for '{unit_nm}': {e}")
            disposal = unit_geom  # fall back to full area

        if disposal.is_empty:
            skipped += 1
            continue

        # Drop tiny slivers
        if disposal.area < MIN_AREA_M2:
            skipped += 1
            continue

        # Drop tiny sub-polygon parts before simplification
        from shapely.geometry import MultiPolygon, Polygon
        if hasattr(disposal, 'geoms'):
            parts = [p for p in disposal.geoms if p.area >= MIN_PART_M2]
            if not parts:
                skipped += 1
                continue
            disposal = MultiPolygon(parts) if len(parts) > 1 else parts[0]

        # Simplify (500m tolerance — good enough for zoom 6-11 display)
        disposal = disposal.simplify(500, preserve_topology=True)
        if disposal.is_empty:
            skipped += 1
            continue

        acres = float(grp["GIS_Acres"].sum())

        # Project back to WGS84 for GeoJSON output
        geom_wgs = (
            gpd.GeoSeries([disposal], crs=UTM_CRS)
            .to_crs(WGS84)
            .iloc[0]
        )

        geom_json = json.loads(
            gpd.GeoSeries([geom_wgs]).to_json()
        )["features"][0]["geometry"]

        features.append({
            "type": "Feature",
            "properties": {
                "unit_nm":    unit_nm,
                "risk_level": "Baseline",
                "risk_label": "Baseline",
                "total_acres": round(acres),
            },
            "geometry": geom_json,
        })

    print(f"\nResults: {len(features)} units kept, {skipped} skipped (empty or too small)")

    # ── 5. Save ───────────────────────────────────────────────────────────────
    result = {"type": "FeatureCollection", "features": features}
    with open(OUT_PATH, "w") as fh:
        json.dump(result, fh, separators=(",", ":"))

    file_kb = OUT_PATH.stat().st_size / 1024
    print(f"Saved -> {OUT_PATH}  ({file_kb:.0f} KB)")


if __name__ == "__main__":
    main()
