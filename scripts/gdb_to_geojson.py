"""
gdb_to_geojson.py
STATUS: ONE-TIME — run when rebuilding the PAD-US tiles (see docs/OPERATIONS.md).
Convert a PAD-US state GDB zip download to a clean GeoJSON file.

Usage:
    python scripts/gdb_to_geojson.py <path-to-zip> <output.geojson>

Example:
    python scripts/gdb_to_geojson.py data/PADUS4_1_State_WY_GDB_KMZ.zip data/pad-us-wy.geojson
"""

import sys
import json
import zipfile
import tempfile
import os
import pyogrio

# Fields we want to keep — everything else is dropped to keep the file lean
KEEP_FIELDS = [
    "Unit_Nm",    # unit name (e.g. "Bridger-Teton National Forest")
    "Mang_Name",  # managing agency short name (e.g. "USFS", "BLM")
    "Mang_Type",  # FED, STA (state), LOC (local), PVT, etc.
    "GIS_Acres",  # polygon acreage
    "State_Nm",   # state name
    "Category",   # Fee, Easement, Proclamation, Marine, Designation
    "Des_Tp",     # designation type code — present on Category=Designation features, null otherwise
                  # e.g. "WA" (Wilderness Area), "WSA" (Wilderness Study Area),
                  # "IRA" (Inventoried Roadless Area), "NRA" (National Recreation Area)
                  # Frontend has a lookup table (DES_TP_LABELS) to expand these to full names.
                  # Note: d_Des_Tp (the decoded full-text version) is also available in the GDB
                  # if we ever want to drop the JS lookup — for now the code is leaner in tiles.
]

# Layer preference order — Combined is best; fall back to Fee if not present
# PAD-US names the combined layer differently per release, so we match substrings
PREFERRED_LAYERS = [
    "Comb",   # e.g. PADUS4_1Comb_DOD_Trib_NGP_Fee_Desig_Ease_State_WY
    "Fee",    # fee-owned parcels (largest subset)
    "Easement",
]


def find_gdb_in_zip(zip_path):
    """Return the path to the .gdb folder inside the zip, or None."""
    with zipfile.ZipFile(zip_path) as zf:
        for name in zf.namelist():
            if ".gdb/" in name or name.endswith(".gdb"):
                # Return the gdb folder name (e.g. "PADUS4_1_State_WY.gdb")
                parts = name.split("/")
                for part in parts:
                    if part.endswith(".gdb"):
                        return part
    return None


def pick_layer(available_layers):
    """Choose the best available layer from the GDB."""
    for preferred in PREFERRED_LAYERS:
        for layer in available_layers:
            if preferred.lower() in layer.lower():
                return layer
    # Fall back to the first polygon layer
    return available_layers[0] if available_layers else None


def convert(zip_path, output_path):
    print(f"Opening zip: {zip_path}")

    gdb_name = find_gdb_in_zip(zip_path)
    if not gdb_name:
        print("ERROR: No .gdb found inside the zip file.")
        sys.exit(1)

    # Extract zip to a temp directory so pyogrio can read the GDB
    with tempfile.TemporaryDirectory() as tmpdir:
        print(f"Extracting to temp directory...")
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(tmpdir)

        gdb_path = os.path.join(tmpdir, gdb_name)
        print(f"GDB path: {gdb_path}")

        # List available layers
        available = pyogrio.list_layers(gdb_path)
        layer_names = [str(row[0]) for row in available]
        print(f"Available layers: {layer_names}")

        chosen = pick_layer(layer_names)
        if not chosen:
            print("ERROR: No usable layer found in GDB.")
            sys.exit(1)

        print(f"Reading layer: {chosen}")
        gdf = pyogrio.read_dataframe(gdb_path, layer=chosen)

        print(f"Total features: {len(gdf)}")
        print(f"Available fields: {list(gdf.columns)}")

        # Keep only the fields we want (plus geometry)
        existing_keep = [f for f in KEEP_FIELDS if f in gdf.columns]
        missing = [f for f in KEEP_FIELDS if f not in gdf.columns]
        if missing:
            print(f"Note: fields not found in this layer (will be skipped): {missing}")

        gdf = gdf[existing_keep + ["geometry"]]

        # Reproject to WGS84 (EPSG:4326) if needed — MapLibre requires it
        if gdf.crs and gdf.crs.to_epsg() != 4326:
            print(f"Reprojecting from {gdf.crs} to EPSG:4326...")
            gdf = gdf.to_crs(epsg=4326)

        # Drop rows with no geometry
        before = len(gdf)
        gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty]
        dropped = before - len(gdf)
        if dropped:
            print(f"Dropped {dropped} features with null/empty geometry.")

        print(f"Writing {len(gdf)} features to {output_path}...")
        pyogrio.write_dataframe(gdf, output_path, driver="GeoJSON")
        print("Done.")

        # Print a sample feature so we can verify fields look right
        print("\nSample feature properties:")
        row = gdf.iloc[0]
        for col in gdf.columns:
            if col != "geometry":
                print(f"  {col}: {row[col]}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)

    zip_path = sys.argv[1]
    output_path = sys.argv[2]

    if not os.path.exists(zip_path):
        print(f"ERROR: Input file not found: {zip_path}")
        sys.exit(1)

    convert(zip_path, output_path)
