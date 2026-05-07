# Claude rules for this project

## What we're building and why
This is the first centralized news and threat tracker for US federal land. The target user is anyone who hikes, hunts, camps, ranches, or lives near public land — they should be able to open the map, see what's happening to land they use, and know who to contact about it.

**Priority order for new work:**
1. **News pipeline** — fetch articles from conservation outlets, match them to land units on the map, show pins. News uses plain language and is far easier to match accurately than bill text. This is the MVP.
2. **Legislative pipeline** — partially built; lower priority until the news layer ships. Reading raw bill text to extract land names is genuinely hard and produces noisy matches.
3. **Land use data** — what is each parcel actually used for (drilling, grazing, recreation, timber)? Possible sources include BLM RMP documents and USFS forest plans. Deferred until pipelines 1 and 2 are stable.

Do not gold-plate the legislative pipeline or start land-use work until the news layer is working end-to-end.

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
