# Research brief: US Public Lands at Risk

This is the brief for research sessions (Claude Cowork or otherwise) gathering news
stories for **US Public Lands at Risk** — a news tracker for US federal land. Anyone
who hikes, hunts, camps, ranches, or lives near public land should be able to open the
map, see what's happening to land they use, and know who to contact about it.

The output of a research session gets pasted into a Claude Code session in this repo
and imported onto the live map. This doc exists so that output arrives in a shape
Claude Code can use directly, without a round trip to ask what you meant.

---

## What to look for

News coverage — mainstream outlets, not blogs or advocacy sites — of specific actions
or proposals affecting a specific, identifiable piece of federal land: national parks,
monuments, forests, wildlife refuges, or BLM land. Examples of what counts:

- A monument boundary reduced or expanded
- Land proposed or approved for sale, transfer, or leasing (mining, oil & gas, grazing)
- Access restricted or expanded (road closures, new permits, trail/area shutdowns)
- Agency budget or staffing cuts affecting a specific park/forest/refuge's operations
- Legal or legislative action targeting a specific unit's protected status
- Environmental damage or disaster (fire, drought, spill) with a management angle

**Stories come in waves, not a steady daily drip.** A single controversy (e.g. a
monument's boundaries, or one forest's timber sale) can generate a dozen articles over
a few weeks, then nothing for months. It's fine — expected, even — to go deep on one
issue in a session rather than doing a broad daily sweep. Follow the wave.

**Skip:** routine/celebratory park news (visitor numbers, ranger hiring, new
amenities) unless it ties to one of the categories above. Generic climate or
environmental stories with no specific federal land unit named.

---

## What each story needs, to actually go on the map

The map places a pin by matching a story to one exact land management unit. Vague
location info ("a national forest in Montana") can't be placed — it has to be a real,
specific unit. For each story, gather:

| Field | What it means | Notes |
|---|---|---|
| `headline` | The article's actual headline | |
| `url` | Direct link to the article | Must be the canonical article URL, not a redirect/tracking link |
| `source` | Outlet name | e.g. "Associated Press", "NPR" — mainstream outlets only |
| `date` | Publish date | `YYYY-MM-DD` |
| `unit_name` | The **exact official name** of the land unit | e.g. "Grand Staircase-Escalante National Monument", not "a monument in Utah". If the article covers a broad policy affecting many units, list them separately, one per unit. |
| `agency` | Which agency manages it | One of: BLM, USFS, NPS, FWS, USBR, DOD, or Tribal |
| `state` | State (two-letter) the unit is in | Needed to disambiguate — some unit names repeat across states |
| `summary` | 1–3 sentences, **in your own words**, after reading the actual article | Not a copy-paste excerpt — this is what readers see on the map, and reusing the outlet's wording verbatim is a copyright problem, not just a style one |
| `tags` | Short labels for the type of issue | e.g. `land-sale`, `monument-reduction`, `leasing`, `access-restriction`, `budget-cuts`, `legal-action`, `protection-expansion` — invent new ones as needed, keep them kebab-case |

If a story genuinely can't be pinned to one specific unit (e.g. it's about a whole
state's BLM holdings), say so rather than guessing — Claude Code can decide whether
it's usable as-is or needs to be dropped.

You do **not** need to find lat/lon or map coordinates yourself — Claude Code
resolves the exact unit name against a local land-unit index and gets boundaries from
that. Getting the unit name exactly right is what matters.

---

## Output format

Bring results back as a JSON array, one object per story, using the field names above
exactly:

```json
[
  {
    "headline": "Trump reduces the size of 2 national monuments in Utah",
    "url": "https://www.pbs.org/newshour/nation/trump-reduces-the-size-of-2-national-monuments-in-utah-as-republicans-reshape-land-management",
    "source": "PBS NewsHour",
    "date": "2026-08-11",
    "unit_name": "Grand Staircase-Escalante National Monument",
    "agency": "BLM",
    "state": "UT",
    "summary": "President Trump signed proclamations shrinking Grand Staircase-Escalante and Bears Ears national monuments, reversing protections put in place by prior administrations.",
    "tags": ["monument-reduction"]
  },
  {
    "headline": "Trump reduces the size of 2 national monuments in Utah",
    "url": "https://www.pbs.org/newshour/nation/trump-reduces-the-size-of-2-national-monuments-in-utah-as-republicans-reshape-land-management",
    "source": "PBS NewsHour",
    "date": "2026-08-11",
    "unit_name": "Bears Ears National Monument",
    "agency": "BLM",
    "state": "UT",
    "summary": "President Trump signed proclamations shrinking Grand Staircase-Escalante and Bears Ears national monuments, reversing protections put in place by prior administrations.",
    "tags": ["monument-reduction"]
  }
]
```

(Note the same article produced two entries above, one per unit it affects — that's
the expected pattern for multi-unit stories.)

If JSON is inconvenient mid-session, a markdown table with the same columns works too
— it just needs another step to convert before import.