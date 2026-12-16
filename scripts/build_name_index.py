"""
build_name_index.py
STATUS: ONE-TIME — run when rebuilding the PAD-US tiles (see docs/OPERATIONS.md).
Builds the unit name index (unit name → agency, total acres, feature count,
bounds) from a PAD-US GeoJSON. generate_stories.py reads it to write
public/data/search-index.json.

Usage:
    scripts/venv/Scripts/python.exe scripts/build_name_index.py <input.geojson> <output.json>
"""

import geopandas as gpd
import json
import sys
import os

def build_index(geojson_path, out_path):
    print(f"Loading {geojson_path}...")
    gdf = gpd.read_file(geojson_path)
    
    index = {}
    unnamed_count = 0
    unnamed_acres = 0
    
    print("Building index...")
    for idx, row in gdf.iterrows():
        unit_nm = row.get("Unit_Nm")
        
        # Discard unnamed or "Unknown" units
        if not unit_nm or str(unit_nm).strip() == "" or str(unit_nm).lower() == "unknown":
            unnamed_count += 1
            acres = row.get("GIS_Acres")
            if acres:
                try:
                    unnamed_acres += float(acres)
                except ValueError:
                    pass
            continue
            
        unit_nm = str(unit_nm).strip()
        agency = row.get("Mang_Name", "Unknown")
        
        acres = row.get("GIS_Acres", 0)
        try:
            acres = float(acres) if acres else 0.0
        except ValueError:
            acres = 0.0
            
        geom = row.geometry
        if geom is None or geom.is_empty:
            continue
            
        bounds = geom.bounds # (minx, miny, maxx, maxy)
        
        if unit_nm not in index:
            index[unit_nm] = {
                "agency": agency,
                "total_acres": 0.0,
                "feature_count": 0,
                "bounds": [float('inf'), float('inf'), float('-inf'), float('-inf')]
            }
            
        entry = index[unit_nm]
        entry["total_acres"] += acres
        entry["feature_count"] += 1
        
        # Expand bounding box to encompass all polygons of this unit
        entry["bounds"][0] = min(entry["bounds"][0], bounds[0])
        entry["bounds"][1] = min(entry["bounds"][1], bounds[1])
        entry["bounds"][2] = max(entry["bounds"][2], bounds[2])
        entry["bounds"][3] = max(entry["bounds"][3], bounds[3])
        
    print(f"Indexed {len(index)} unique named units.")
    print(f"Discarded {unnamed_count} unnamed polygons (Totaling {unnamed_acres:,.0f} acres).")
    
    # Round bounding boxes to 5 decimal places to save space
    for key in index:
        index[key]["bounds"] = [round(b, 5) for b in index[key]["bounds"]]
        index[key]["total_acres"] = round(index[key]["total_acres"], 1)
    
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(index, f, indent=2)
        
    print(f"Saved index to {out_path}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python build_name_index.py <input.geojson> <output.json>")
        sys.exit(1)
        
    build_index(sys.argv[1], sys.argv[2])
