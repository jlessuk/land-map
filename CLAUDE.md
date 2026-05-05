# Land Map — Claude Instructions

This is a personal, zero-budget public lands news map project. The rules below are self-imposed guardrails to prevent accidental damage to the user's system, GitHub account, or Cloudflare account, and to keep the codebase secure throughout the build.

---

## Scope Boundary — Stay Inside the Project

- **Only create, edit, or delete files within this project directory.** Never touch files outside it.
- Never modify system files, PATH, environment variables, or registry entries.
- Never install software globally without asking first — this includes `npm install -g`, `apt install`, Homebrew packages, or WSL configuration. Ask, describe what will be installed and why, then wait for a yes.
- If a script needs a dependency not already on the system, flag it and ask before running any install command.

---

## Git & GitHub — Require Explicit Confirmation

- **Never run `git push` without asking first.** Always show what will be pushed (branch, commits, files) and wait for an explicit "yes" before pushing.
- **Never `git push --force` or `git push --force-with-lease` under any circumstances** unless the user explicitly types the instruction themselves in chat.
- Never delete a local or remote branch without confirmation.
- Never amend a commit that has already been pushed.
- Never modify `.github/workflows/` files without showing the full diff and waiting for approval — a broken workflow wastes GitHub Actions minutes and can expose secrets.
- Never create, rotate, or store GitHub tokens or deploy keys.
- Never change repo visibility, collaborator settings, or webhook configuration.
- Always use `.gitignore` to exclude secrets, large data files, and local config before they can be accidentally committed.

---

## Cloudflare — Ask Before Any Configuration Change

- **Never change Cloudflare Pages build settings, environment variables, or deployment hooks** without describing the change and waiting for confirmation.
- **Never upload files to R2** without stating the filename, size, and destination bucket and getting an explicit yes.
- Never modify Cloudflare DNS records, SSL/TLS settings, firewall rules, or Access policies — these are account-wide and can break unrelated sites.
- Never create or modify Cloudflare Workers, KV namespaces, or D1 databases unless they are explicitly part of an agreed build step.
- Never add or modify Cloudflare API tokens or Wrangler authentication.
- All R2 bucket access for this project should be **public read, no public write** — never configure a bucket with public write access.

---

## Secrets & Credentials — Never in Source

- **Never hardcode API keys, tokens, passwords, or account IDs in any source file**, including `index.html`, JS files, Python scripts, or GitHub Actions YAML.
- Any value that is sensitive goes in: a `.env` file (never committed), a GitHub Actions secret, or a Cloudflare Pages environment variable — never inline.
- Always add `.env` and any `*secret*`, `*token*`, `*key*` filename patterns to `.gitignore` before creating those files.
- If a free-tier service (GDELT BigQuery, etc.) requires a credential later in the build, stop and ask how the user wants to manage it before writing any code that references it.

---

## Frontend Code Security

- **No `innerHTML` assignments with untrusted or external data.** Use `textContent` for story headlines, unit names, and any data that comes from JSON files or RSS feeds. If HTML rendering is genuinely needed, sanitize with DOMPurify first.
- **No `eval()`, `new Function()`, or dynamic script injection** anywhere in the codebase.
- All external scripts loaded via CDN must include a **Subresource Integrity (SRI) hash** — generate one at https://www.srihash.org before adding any `<script src="...">` tag. This prevents supply-chain attacks if a CDN is compromised.
- The map tiles and story JSON are read-only public data. Never build any write path (form submission, POST request, user login) into the frontend without a dedicated security review step.
- **CORS:** The Cloudflare R2 bucket only needs to allow GET from the Pages domain. Never set `Access-Control-Allow-Origin: *` with credentials, and never enable write methods in CORS config.
- Never render story URLs directly as `href` without validating the scheme is `http` or `https` — this prevents `javascript:` URL injection if a bad story ever gets into `stories.json`.

---

## Data Pipeline Security

- RSS feed URLs are hardcoded in the fetcher script — never pull feed URLs from an external config file that could be tampered with.
- The NLP tagger writes to `pending.json` only — it never writes directly to `stories.json`. The human review step is the gate.
- `stories.json` is the only file the frontend reads for story data. It must only contain approved, reviewed entries.
- GitHub Actions workflows should use **pinned action versions** (e.g., `actions/checkout@v4` with a full commit SHA for security-sensitive steps) rather than floating tags.
- Never log full article body content in GitHub Actions output — headlines and URLs are fine, body text could contain PII or injected content.

---

## Large Files — Keep Git Lean

- **Never commit PMTiles or MBTiles files to the git repository.** These belong in Cloudflare R2. Commit only the scripts that generate them.
- Never commit the raw PAD-US GeoJSON download (~2 GB). Add `data/*.geojson`, `data/*.mbtiles`, `data/*.pmtiles` to `.gitignore` immediately.
- GitHub has a 100 MB file size hard limit and a 1 GB repo soft limit — a single accidental commit of a large file can corrupt the repo history.

---

## Confirmation Checklist — Always Ask Before

| Action | Why |
|---|---|
| `git push` (any form) | Visible to others, hard to undo |
| Any `npm install -g` or system package install | Affects the whole machine |
| Any Cloudflare dashboard change | Account-wide risk |
| Any R2 upload | Costs storage, public once uploaded |
| Adding or changing a GitHub Actions workflow | Can expose secrets, burns CI minutes |
| Deleting any file not created in this session | Could be the user's existing work |
| Running any script that makes outbound HTTP requests | Should be intentional |

---

## Free Tier Limits — Never Breach These

Every tool in this project must remain on its free tier. Before writing any code that consumes a metered resource, check the limits below. If usage is approaching a limit, stop and flag it before proceeding.

### Cloudflare R2 (tile storage)
| Metric | Free Limit | Our Expected Usage | Action if Approaching |
|---|---|---|---|
| Storage | 10 GB/month | ~400 MB (state) → ~2 GB (national) | Compress tiles further; drop low-zoom layers |
| Class B reads (GET) | 10,000,000/month | ~100–500 per map session | Add cache headers; monitor in R2 dashboard |
| Class A writes (PUT/DELETE) | 1,000,000/month | ~1–2 per pipeline run | Keep pipeline to one upload per run |
| Egress | Free (no limit) | N/A | — |

- **Never upload a PMTiles file larger than 2 GB to R2** — that is 20% of the monthly storage allowance in a single file and leaves no headroom.
- Set `Cache-Control: public, max-age=86400` on all R2 tile responses so repeat visitors don't count as new Class B reads.
- Never write a pipeline step that deletes and re-uploads the full PMTiles file daily — upload only if the source data changed.

### Cloudflare Pages (frontend hosting)
| Metric | Free Limit | Our Expected Usage |
|---|---|---|
| Builds/month | 500 | ~30 (one per day) |
| Bandwidth | Unlimited | — |
| Concurrent builds | 1 | — |

- Never configure auto-deploy triggers that could fire more than once per hour (e.g., do not trigger a Pages build on every commit to a branch that receives frequent pushes).

### GitHub Actions (pipeline automation)
| Metric | Free Limit | Our Expected Usage |
|---|---|---|
| Minutes/month | Unlimited (public repo) | ~5 min/day = ~150 min/month |
| Artifact storage | 500 MB | Not used — no artifacts stored |

- **The repo must remain public** to keep GitHub Actions free. Never change repo visibility to private.
- Never store build artifacts in GitHub Actions — all outputs go directly to the repo or R2.
- Keep the daily pipeline under 10 minutes. If it creeps past that, optimize before adding new steps.

### OpenFreeMap (base map tiles)
- Completely free, community-funded, no API key, no stated rate limit.
- If the service has an outage, the fallback is to configure Stadia Maps (free tier: 200,000 tile requests/month) — but do not switch unless OpenFreeMap is actually down.
- Never self-host base map tiles — that would require far more R2 storage than the free tier allows.

### USGS / BLM / USFS APIs (geo data)
- All are free, unauthenticated, and rate-limit-free for reasonable use.
- Never write a script that polls these APIs more than once per day. Download data once; cache it locally.

### GDELT BigQuery (Phase 4+, not yet active)
| Metric | Free Limit |
|---|---|
| Query data processed | 1 TB/month |

- When GDELT is added, always use `SELECT` with column filtering and `WHERE` clauses — never `SELECT *` on a full table. A careless query can consume the entire monthly quota in seconds.
- Never run GDELT queries in an automated loop without a hard row/byte limit on the query.

---

## What Is Safe to Do Without Asking

- Creating or editing files within this project directory
- Running local dev servers (`python -m http.server`, `npx serve`, etc.)
- Reading files anywhere in the project
- Running `git status`, `git diff`, `git log`
- Running `git add` and `git commit` (but not push)
- Installing local (non-global) npm packages inside the project (`npm install` without `-g`)
- Running Tippecanoe or pmtiles CLI on local data files
