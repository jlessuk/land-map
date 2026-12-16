#!/usr/bin/env python3
"""
upload_to_r2.py
STATUS: ONE-TIME — run after rebuilding the tiles or name index (see docs/OPERATIONS.md).
Uploads a large file to Cloudflare R2 via the land-map-upload Worker,
using multipart upload in 50 MB chunks.

Usage:
    scripts/venv/Scripts/python.exe scripts/upload_to_r2.py <local_file> <r2_key>

Example:
    scripts/venv/Scripts/python.exe scripts/upload_to_r2.py \
        data/pad-us-national.pmtiles pad-us-national.pmtiles
"""

import json
import os
import sys
from pathlib import Path

import requests

ROOT          = Path(__file__).resolve().parent.parent
WORKER_URL    = "https://land-map-upload.jonahdaxlessuk.workers.dev"
CHUNK_SIZE    = 50 * 1024 * 1024   # 50 MB per part

def get_secret():
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.startswith("UPLOAD_SECRET="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    secret = os.environ.get("UPLOAD_SECRET")
    if secret:
        return secret
    print("ERROR: UPLOAD_SECRET not found in .env or environment.", file=sys.stderr)
    sys.exit(1)

def main():
    if len(sys.argv) < 3:
        print(f"Usage: {sys.argv[0]} <local_file> <r2_key>")
        sys.exit(1)

    local_path = Path(sys.argv[1])
    r2_key     = sys.argv[2]
    secret     = get_secret()

    if not local_path.exists():
        print(f"ERROR: {local_path} not found")
        sys.exit(1)

    file_size = local_path.stat().st_size
    n_parts   = (file_size + CHUNK_SIZE - 1) // CHUNK_SIZE
    print(f"Uploading {local_path.name} ({file_size/1e9:.2f} GB) -> r2:{r2_key}")
    print(f"  {n_parts} parts x {CHUNK_SIZE//1e6:.0f} MB")

    headers = {"Authorization": f"Bearer {secret}"}
    session = requests.Session()

    # ── 1. Init ───────────────────────────────────────────────────────────
    r = session.post(f"{WORKER_URL}/init", params={"key": r2_key}, headers=headers, timeout=30)
    r.raise_for_status()
    upload_id = r.json()["uploadId"]
    print(f"  Upload ID: {upload_id}")

    # ── 2. Upload parts ───────────────────────────────────────────────────
    completed_parts = []
    try:
        with open(local_path, "rb") as f:
            for part_num in range(1, n_parts + 1):
                chunk = f.read(CHUNK_SIZE)
                if not chunk:
                    break

                mb_done = ((part_num - 1) * CHUNK_SIZE + len(chunk)) / 1e6
                print(f"  Part {part_num}/{n_parts}  ({mb_done:.0f} / {file_size/1e6:.0f} MB)", end="\r")

                r = session.put(
                    f"{WORKER_URL}/part",
                    params={"key": r2_key, "uploadId": upload_id, "partNumber": part_num},
                    headers=headers,
                    data=chunk,
                    timeout=120,
                )
                r.raise_for_status()
                result = r.json()
                completed_parts.append({"partNumber": result["partNumber"], "etag": result["etag"]})

        print(f"\n  All {n_parts} parts uploaded")

    except Exception as e:
        print(f"\nERROR during upload: {e}")
        print("Aborting multipart upload...")
        session.delete(
            f"{WORKER_URL}/abort",
            params={"key": r2_key, "uploadId": upload_id},
            headers=headers, timeout=30
        )
        sys.exit(1)

    # ── 3. Complete ───────────────────────────────────────────────────────
    r = session.post(
        f"{WORKER_URL}/complete",
        params={"key": r2_key, "uploadId": upload_id},
        headers=headers,
        json=completed_parts,
        timeout=60,
    )
    r.raise_for_status()
    print(f"  Complete: {r.json()}")
    print(f"\nDone! https://pub-bdc2c7b1ac9a4433b370860680b9321f.r2.dev/{r2_key}")


if __name__ == "__main__":
    main()
