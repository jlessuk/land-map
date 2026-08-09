-- D1 schema for the news story approval queue.
--
-- Candidates arrive from discovery (url/headline/source/date/query only) as
-- status='pending'. Everything unit-specific — unit_name, agency, bounds,
-- summary, tags — is filled in by a human at approval time in the review
-- UI, after they've actually read the article. There is no automated
-- unit-matching step; unit_name etc. are nullable until approved.
--
-- Apply with: wrangler d1 execute land-map-stories --file=schema.sql --remote
-- NOTE: rerunning this against a database from the previous schema version
-- will fail (NOT NULL / column changes aren't ALTERable in place) — drop the
-- table first: wrangler d1 execute land-map-stories --command="DROP TABLE IF EXISTS stories" --remote

CREATE TABLE IF NOT EXISTS stories (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  url         TEXT NOT NULL UNIQUE,
  headline    TEXT NOT NULL,
  source      TEXT NOT NULL,
  date        TEXT,
  query       TEXT,      -- which search query surfaced this, for reviewer context

  -- Filled in at approval time, by the reviewer:
  unit_name   TEXT,
  agency      TEXT,
  state_nm    TEXT,
  total_acres REAL,
  bounds      TEXT,      -- JSON [minx, miny, maxx, maxy], for map pin placement
  summary     TEXT,      -- the reviewer's own words, after reading the article
  tags        TEXT NOT NULL DEFAULT '[]',  -- JSON array, e.g. ["sale-risk"]

  status      TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
  created_at  TEXT NOT NULL DEFAULT (datetime('now')),
  reviewed_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_stories_status ON stories(status);
CREATE INDEX IF NOT EXISTS idx_stories_unit   ON stories(unit_name);
