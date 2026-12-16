#!/usr/bin/env python3
"""
build_national_geojson.py
STATUS: ONE-TIME — run when rebuilding the PAD-US tiles (see docs/OPERATIONS.md).
Downloads PAD-US 4.1 state GDB zips from USGS ScienceBase for all 50 states
+ DC, converts each to GeoJSON using the same pipeline as gdb_to_geojson.py,
and writes a single combined national GeoJSON.

Already-downloaded state zips are reused — safe to re-run if interrupted.

Usage:
    scripts/venv/Scripts/python.exe scripts/build_national_geojson.py

Output: data/pad-us-national.geojson

Then run in WSL (MBTiles go to /tmp: SQLite fails on synced folders):
    tippecanoe -o /tmp/pad-us-national.mbtiles -z14 -Z4 -l padus \\
        --drop-densest-as-needed data/pad-us-national.geojson
    pmtiles convert /tmp/pad-us-national.mbtiles /tmp/pad-us-national.pmtiles
and upload the .pmtiles with upload_to_r2.py.
"""

import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

import pyogrio
import requests

ROOT      = Path(__file__).resolve().parent.parent
DATA_DIR  = ROOT / "data" / "states"
OUT_PATH  = ROOT / "data" / "pad-us-national.geojson"

DATA_DIR.mkdir(parents=True, exist_ok=True)

# Fields to keep — same as gdb_to_geojson.py
KEEP_FIELDS = [
    "Unit_Nm", "Mang_Name", "Mang_Type", "GIS_Acres",
    "State_Nm", "Category", "Des_Tp",
]

PREFERRED_LAYERS = ["Comb", "Fee", "Easement"]

SCIENCEBASE_API  = "https://www.sciencebase.gov/catalog"

US_STATES = [
    "AK","AL","AR","AZ","CA","CO","CT","DC","DE","FL","GA","HI","IA","ID",
    "IL","IN","KS","KY","LA","MA","MD","ME","MI","MN","MO","MS","MT","NC",
    "ND","NE","NH","NJ","NM","NV","NY","OH","OK","OR","PA","RI","SC","SD",
    "TN","TX","UT","VA","VT","WA","WI","WV","WY",
]


# ── ScienceBase helpers ───────────────────────────────────────────────────────

def find_state_url(abbr, session):
    """
    Search ScienceBase for the PAD-US 4.1 GDB zip for a given state.
    Returns a (item_id, download_url) tuple, or (None, None).

    Strategy:
      1. Search by filename pattern PADUS4_1_State_{abbr}_GDB_KMZ.zip
      2. Pull the item ID, then use the catalog file/get endpoint which
         reliably serves the first attached file.
    """
    filename = f"PADUS4_1_State_{abbr}_GDB_KMZ.zip"
    search_url = f"{SCIENCEBASE_API}/items"
    params = {
        "q":      filename,
        "max":    5,
        "fields": "id,title,files",
        "format": "json",
    }
    try:
        resp = session.get(search_url, params=params, timeout=20)
        resp.raise_for_status()
        items = resp.json().get("items", [])
    except Exception as e:
        print(f"  [{abbr}] ScienceBase search failed: {e}", file=sys.stderr)
        return None, None

    for item in items:
        item_id = item.get("id", "")
        for f in item.get("files", []):
            name = f.get("name", "")
            if name == filename or (f"_{abbr}_" in name and "_GDB" in name and name.endswith(".zip")):
                # Prefer the catalog file/get URL — more reliable than downloadUri
                download_url = (
                    f"{SCIENCEBASE_API}/file/get/{item_id}"
                    f"?f=__disk__{name}"
                )
                return item_id, download_url

    return None, None


def find_cached_zip(abbr):
    """Return local path for an already-downloaded state zip, or None."""
    # 1. Original WY-style zip in data/
    p = ROOT / "data" / f"PADUS4_1_State_{abbr}_GDB_KMZ.zip"
    if p.exists() and p.stat().st_size > 0:
        return p
    # 2. Standard ScienceBase filename in data/states/
    p = DATA_DIR / f"PADUS4_1_State_{abbr}_GDB_KMZ.zip"
    if p.exists() and p.stat().st_size > 0:
        return p
    # 3. Legacy pad-us-xx.zip name in data/states/
    p = DATA_DIR / f"pad-us-{abbr.lower()}.zip"
    if p.exists() and p.stat().st_size > 0:
        return p
    return None


def get_state_urls(session):
    """Return {abbr: url} for all states, logging progress."""
    urls = {}
    for abbr in US_STATES:
        if find_cached_zip(abbr):
            urls[abbr] = None   # download_state() will find the local file
            continue

        _, url = find_state_url(abbr, session)
        urls[abbr] = url   # None if not found — will be skipped

    found   = sum(1 for v in urls.values() if v is not None)
    cached  = sum(1 for abbr in US_STATES if find_cached_zip(abbr) is not None)
    print(f"  {found} new URLs found, {cached} already cached locally")
    return urls


# ── GeoJSON conversion (inline from gdb_to_geojson.py) ───────────────────────

def find_gdb_in_zip(zip_path):
    with zipfile.ZipFile(zip_path) as zf:
        for name in zf.namelist():
            parts = name.split("/")
            for part in parts:
                if part.endswith(".gdb"):
                    return part
    return None


def pick_layer(layer_names):
    for preferred in PREFERRED_LAYERS:
        for layer in layer_names:
            if preferred.lower() in layer.lower():
                return layer
    return layer_names[0] if layer_names else None


def zip_to_features(zip_path, state_abbr):
    """Convert a state GDB zip to a list of GeoJSON feature dicts."""
    gdb_name = find_gdb_in_zip(zip_path)
    if not gdb_name:
        print(f"  [{state_abbr}] ERROR: no .gdb found in zip", file=sys.stderr)
        return []

    with tempfile.TemporaryDirectory() as tmpdir:
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(tmpdir)

        gdb_path = os.path.join(tmpdir, gdb_name)
        available = pyogrio.list_layers(gdb_path)
        layer_names = [str(row[0]) for row in available]
        chosen = pick_layer(layer_names)
        if not chosen:
            print(f"  [{state_abbr}] ERROR: no usable layer", file=sys.stderr)
            return []

        gdf = pyogrio.read_dataframe(gdb_path, layer=chosen)
        existing = [f for f in KEEP_FIELDS if f in gdf.columns]
        gdf = gdf[existing + ["geometry"]]

        if gdf.crs and gdf.crs.to_epsg() != 4326:
            gdf = gdf.to_crs(epsg=4326)

        gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty]

        # Convert to feature dicts without writing a file
        geojson_str = gdf.to_json()
        fc = json.loads(geojson_str)
        return fc.get("features", [])


# ── Download helper ───────────────────────────────────────────────────────────

def download_state(abbr, url, session):
    """Download a state zip if not already present. Returns local path or None."""
    cached = find_cached_zip(abbr)
    if cached:
        print(f"  [{abbr}] Using cached {cached.name} ({cached.stat().st_size // 1024 // 1024} MB)")
        return cached

    dest = DATA_DIR / f"pad-us-{abbr.lower()}.zip"

    if not url:
        print(f"  [{abbr}] No download URL found — skipping", file=sys.stderr)
        return None

    print(f"  [{abbr}] Downloading from {url[:80]}...")
    try:
        with session.get(url, stream=True, timeout=120) as r:
            r.raise_for_status()
            total = int(r.headers.get("content-length", 0))
            downloaded = 0
            with open(dest, "wb") as f:
                for chunk in r.iter_content(chunk_size=1024 * 1024):
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total:
                        pct = 100 * downloaded // total
                        print(f"\r    {pct}% ({downloaded // 1024 // 1024} MB)", end="", flush=True)
            print()
        print(f"  [{abbr}] Saved {dest.stat().st_size // 1024 // 1024} MB")
        return dest
    except Exception as e:
        print(f"  [{abbr}] Download failed: {e}", file=sys.stderr)
        if dest.exists():
            dest.unlink()
        return None


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    session = requests.Session()
    session.headers["User-Agent"] = "land-map-pipeline/1.0 (github.com/jlessuk/land-map)"

    print("Querying ScienceBase for state download URLs...")
    state_urls = get_state_urls(session)

    all_features = []
    succeeded = []
    failed = []

    for abbr in US_STATES:
        url = state_urls.get(abbr)
        zip_path = download_state(abbr, url, session)
        if not zip_path:
            failed.append(abbr)
            continue

        print(f"  [{abbr}] Converting GDB -> features...")
        try:
            features = zip_to_features(zip_path, abbr)
            print(f"  [{abbr}] {len(features):,} features")
            all_features.extend(features)
            succeeded.append(abbr)
        except Exception as e:
            print(f"  [{abbr}] Conversion failed: {e}", file=sys.stderr)
            failed.append(abbr)

    print(f"\nTotal features: {len(all_features):,}")
    print(f"States succeeded: {len(succeeded)} / {len(US_STATES)}")
    if failed:
        print(f"States failed/skipped: {failed}")

    print(f"Writing {OUT_PATH}...")
    fc = {"type": "FeatureCollection", "features": all_features}
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(fc, f, separators=(",", ":"))

    mb = OUT_PATH.stat().st_size / 1024 / 1024
    print(f"Done. {OUT_PATH} ({mb:.0f} MB)")
    print()
    print("Next steps (WSL):")
    print("  tippecanoe -o /tmp/pad-us-national.mbtiles -z14 -Z4 -l padus \\")
    print("      --drop-densest-as-needed data/pad-us-national.geojson")
    print("  pmtiles convert /tmp/pad-us-national.mbtiles /tmp/pad-us-national.pmtiles")
    print("  then: upload_to_r2.py /tmp/pad-us-national.pmtiles pad-us-national.pmtiles")




if __name__ == "__main__":
    main()
