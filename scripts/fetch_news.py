#!/usr/bin/env python3
"""
fetch_news.py
STATUS: PARKED — works, not the primary story path (Cowork research is). See docs/OPERATIONS.md.
Finds mainstream national coverage of federal land — national parks,
monuments, forests, refuges, and BLM land — and writes candidate articles
(title/url/source/date only) to data/news-raw.json.

The filter is source, not keyword: routine park news rarely gets picked up
by outlets like AP or NPR, so if a mainstream outlet is covering a national
park/monument/forest/refuge at all, it's usually because something notable
is happening. This replaced an earlier design built on guessing threat-type
keyword phrases ("land transfer", "grazing lease rollback", etc.), which
missed major stories whenever they were phrased differently than expected.

Both sources are queried on topic alone, then filtered to mainstream
outlets in Python afterward — NOT restricted at query time. Two things
forced that: Google News RSS silently ignores any search term combined
with `site:` (confirmed — `site:nytimes.com "national park"` returns the
same generic "recent from nytimes.com" results as `site:nytimes.com`
alone, with zero topic filtering applied), and GDELT's combined
`domainis:` OR-query was never confirmed working either. Post-filtering
in code we control is more reliable than trusting either platform's query
composition.

GDELT is best-effort: it rate-limits at one request per 5 seconds *per
IP*, and that's tripped consistently from both this repo's dev sandbox
and from GitHub Actions runners — cloud IP ranges get shared across many
unrelated GDELT users, so the limit isn't really under our control. When
it fails, Google News still carries the run.

This is discovery only — no scraping, no summaries. Matching a candidate to
a specific land unit and writing its summary happens in the review UI, by a
human who reads the actual article.

Usage:
    scripts/venv/Scripts/python.exe scripts/fetch_news.py [--days 3]
"""

import json
import re
import argparse
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote

import feedparser
import requests

ROOT     = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "news-raw.json"

GDELT_URL = "https://api.gdeltproject.org/api/v2/doc/doc"

# Broad enough to catch anything about federal land, specific enough to
# skip most noise. Not threat-specific — mainstream coverage of these place
# types is itself the signal.
LAND_TERMS = (
    '("national park" OR "national monument" OR "national forest" '
    'OR "wildlife refuge" OR "public lands" OR "Bureau of Land Management")'
)

# The actual filter, applied to results after the fact. Edit as your sense
# of "mainstream" changes. Domains are matched against GDELT's `domain`
# field (exact); keywords are matched as substrings against Google News'
# human-readable `source` field (it doesn't expose a clean domain).
MAINSTREAM_OUTLETS = {
    "apnews.com":         "associated press",
    "reuters.com":        "reuters",
    "nytimes.com":        "new york times",
    "washingtonpost.com": "washington post",
    "npr.org":            "npr",
    "cnn.com":             "cnn",
    "cbsnews.com":        "cbs news",
    "nbcnews.com":        "nbc news",
    "abcnews.go.com":     "abc news",
    "usatoday.com":       "usa today",
    "theguardian.com":    "guardian",
    "politico.com":       "politico",
    "axios.com":          "axios",
    "thehill.com":        "the hill",
    "wsj.com":            "wsj",
    "bloomberg.com":      "bloomberg",
}
MAINSTREAM_DOMAINS  = set(MAINSTREAM_OUTLETS.keys())
MAINSTREAM_KEYWORDS = list(MAINSTREAM_OUTLETS.values())

_TAG_RE = re.compile(r"<[^>]+>")


def strip_html(s):
    return re.sub(r"\s+", " ", _TAG_RE.sub(" ", s or "")).strip()


def is_mainstream_source(source_name):
    name = (source_name or "").lower()
    return any(k in name for k in MAINSTREAM_KEYWORDS)


def fetch_gdelt(cutoff):
    params = {
        "query": f"{LAND_TERMS} sourcelang:english",
        "mode": "artlist",
        "maxrecords": 100,
        "format": "json",
        "sort": "datedesc",
        "timespan": "3d",
    }
    try:
        r = requests.get(GDELT_URL, params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
    except json.JSONDecodeError:
        print("    GDELT error: non-JSON response — almost certainly rate-limited (one request/5s per IP, shared across cloud users). Skipping.")
        return []
    except Exception as e:
        print(f"    GDELT error: {e}")
        return []

    articles = []
    for a in data.get("articles", []):
        domain = a.get("domain") or ""
        if domain not in MAINSTREAM_DOMAINS:
            continue

        pub_date = None
        seendate = a.get("seendate")  # e.g. "20260809T221000Z"
        if seendate:
            try:
                pub_date = datetime.strptime(seendate, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
            except ValueError:
                pass
        if pub_date and pub_date < cutoff:
            continue

        articles.append({
            "source":    domain,
            "title":     strip_html(a.get("title", "")),
            "url":       a.get("url", ""),
            "published": pub_date.strftime("%Y-%m-%d") if pub_date else None,
            "query":     "mainstream (GDELT)",
        })
    return articles


def fetch_google_news(cutoff):
    """
    One broad topic query, no site: restriction (confirmed broken when
    combined with search terms — see module docstring). Filtered to
    mainstream outlets afterward by source name.
    """
    url = f"https://news.google.com/rss/search?q={quote(LAND_TERMS)}&hl=en-US&gl=US&ceid=US:en"
    try:
        parsed = feedparser.parse(url)
    except Exception as e:
        print(f"    Google News error: {e}")
        return []

    articles = []
    for entry in parsed.entries:
        # Strip the ?oc=5 tracking suffix; the article token itself is
        # stable, which is what dedup (D1's UNIQUE(url)) relies on.
        link = entry.get("link", "").strip().split("?")[0]
        if not link:
            continue

        # Google News titles are "Headline - Source Name"; prefer the
        # dedicated <source> tag when feedparser exposes it, else split.
        title  = strip_html(entry.get("title", ""))
        source = None
        src_field = entry.get("source")
        if isinstance(src_field, dict):
            source = src_field.get("title")
        if not source and " - " in title:
            title, source = title.rsplit(" - ", 1)

        if not is_mainstream_source(source):
            continue

        pub_date = None
        t = getattr(entry, "published_parsed", None)
        if t:
            try:
                pub_date = datetime(*t[:6], tzinfo=timezone.utc)
            except Exception:
                pass
        if pub_date and pub_date < cutoff:
            continue

        articles.append({
            "source":    source,
            "title":     title,
            "url":       link,
            "published": pub_date.strftime("%Y-%m-%d") if pub_date else None,
            "query":     "mainstream (Google News)",
        })
    return articles


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=3,
                        help="Max article age in days (default: 3 — this runs daily, with overlap)")
    args = parser.parse_args()

    cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)
    articles  = []
    seen_urls = set()

    def add_all(new_articles):
        added = 0
        for a in new_articles:
            if not a["url"] or a["url"] in seen_urls:
                continue
            seen_urls.add(a["url"])
            articles.append(a)
            added += 1
        return added

    print("GDELT...")
    print(f"  {add_all(fetch_gdelt(cutoff))} mainstream articles")

    print("Google News...")
    print(f"  {add_all(fetch_google_news(cutoff))} mainstream articles")

    print(f"\n{len(articles)} total candidate articles")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(articles, f, indent=2, ensure_ascii=False)
    print(f"Saved -> {OUT_PATH}  ({OUT_PATH.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
