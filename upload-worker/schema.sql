-- D1 schema for the news story approval queue.
-- Apply with: wrangler d1 execute land-map-stories --file=schema.sql [--remote]

CREATE TABLE IF NOT EXISTS stories (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  url         TEXT NOT NULL UNIQUE,
  unit_name   TEXT NOT NULL,
  agency      TEXT NOT NULL,
  state_nm    TEXT,
  total_acres REAL,
  bounds      TEXT,     -- JSON [minx, miny, maxx, maxy], for map pin placement
  headline    TEXT NOT NULL,
  source      TEXT NOT NULL,
  date        TEXT,
  summary     TEXT,
  match_type  TEXT,      -- exact | alias | fuzzy — context for the reviewer
  tags        TEXT NOT NULL DEFAULT '[]',  -- JSON array, e.g. ["sale-risk"]; set by the reviewer
  status      TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
  created_at  TEXT NOT NULL DEFAULT (datetime('now')),
  reviewed_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_stories_status ON stories(status);
CREATE INDEX IF NOT EXISTS idx_stories_unit   ON stories(unit_name);
