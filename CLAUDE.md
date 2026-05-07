# Claude rules for this project

## After every code or data change
Update `README.md`. The tracked threats table, roadmap checkboxes, and "currently tracked" date must stay current. README is the single source of truth — if it's stale, it's wrong.

## Git
- Never `git push` without explicit user confirmation.
- Never `git push --force` under any circumstances.
- Never commit `.env`, `data/*.geojson`, `data/*.json`, `data/*.pmtiles`, or anything in `data/`.
- `public/data/at-risk.geojson` is the exception — it IS committed (it's the live map data).

## Python pipeline
- Always use `scripts/venv/Scripts/python.exe`, not system Python.
- Set `OGR_GEOJSON_MAX_OBJ_SIZE=0` before running any script that reads the national GeoJSON.
- MBTiles must be written to `/tmp/` in WSL, not the OneDrive path (SQLite fails on OneDrive).

## Infrastructure limits (free tier)
- Cloudflare R2: 10 GB storage, 10M reads/month. Check before uploading large files.
- Cloudflare Pages: 500 builds/month. Don't push trivial changes repeatedly.
- Never add a paid service or API key without asking first.

## Dev server
- Always use `npm run dev` (Vite). Never `python -m http.server` — it breaks PMTiles range requests.
