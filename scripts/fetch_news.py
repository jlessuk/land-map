#!/usr/bin/env python3
"""
fetch_news.py
Fetches RSS feeds from public-lands news outlets, deduplicates by URL,
and filters by publication age.

Output: data/news-raw.json

Usage:
    scripts/venv/Scripts/python.exe scripts/fetch_news.py [--days 90]
"""

import json
import re
import argparse
from datetime import datetime, timezone, timedelta
from pathlib import Path

import feedparser

ROOT     = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "news-raw.json"

FEEDS = [
    # Focused public lands / conservation outlets
    {"source": "High Country News",       "url": "https://www.hcn.org/feed/"},
    {"source": "Mountain Journal",        "url": "https://mountainjournal.org/feed/"},
    {"source": "National Parks Traveler", "url": "https://nationalparkstraveler.org/feed/"},
    {"source": "The Revelator",          "url": "https://therevelator.org/feed/"},
    {"source": "Wildfire Today",         "url": "https://wildfiretoday.com/feed/"},
    # National environment desks
    {"source": "Grist",                  "url": "https://grist.org/feed/"},
    {"source": "Inside Climate News",    "url": "https://insideclimatenews.org/feed/"},
    {"source": "The Hill Environment",   "url": "https://thehill.com/policy/energy-environment/feed/"},
    # Western state outlets
    {"source": "WyoFile",                "url": "https://wyofile.com/feed/"},
    {"source": "Montana Free Press",     "url": "https://montanafreepress.org/feed/"},
    {"source": "Colorado Sun",           "url": "https://coloradosun.com/feed/"},
    {"source": "Idaho Capital Sun",      "url": "https://idahocapitalsun.com/feed/"},
    {"source": "New Mexico Political Report", "url": "https://nmpoliticalreport.com/feed/"},
    {"source": "Arizona Mirror",         "url": "https://azmirror.com/feed/"},
    {"source": "Nevada Current",         "url": "https://nevadacurrent.com/feed/"},
    {"source": "Utah News Dispatch",     "url": "https://utahnewsdispatch.com/feed/"},
    {"source": "Alaska Beacon",          "url": "https://alaskabeacon.com/feed/"},
    {"source": "New West",               "url": "https://newwest.net/feed/"},
    # Conservation advocacy — writes about specific named units
    {"source": "Earthjustice",           "url": "https://earthjustice.org/news/feed"},
    {"source": "Western Watersheds",     "url": "https://www.westernwatersheds.org/feed/"},
    {"source": "PEER",                   "url": "https://peer.org/feed/"},
]

_TAG_RE = re.compile(r"<[^>]+>")

def strip_html(s):
    return re.sub(r"\s+", " ", _TAG_RE.sub(" ", s or "")).strip()

def parse_date(entry):
    for field in ("published_parsed", "updated_parsed"):
        t = getattr(entry, field, None)
        if t:
            try:
                return datetime(*t[:6], tzinfo=timezone.utc)
            except Exception:
                pass
    return None

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=90,
                        help="Max article age in days (default: 90)")
    args = parser.parse_args()

    cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)
    articles = []
    seen_urls = set()

    for feed_def in FEEDS:
        source = feed_def["source"]
        url    = feed_def["url"]
        print(f"  {source} ...", end=" ", flush=True)

        try:
            parsed = feedparser.parse(url)
        except Exception as e:
            print(f"ERROR: {e}")
            continue

        count = 0
        for entry in parsed.entries:
            link = entry.get("link", "").strip()
            if not link or link in seen_urls:
                continue

            pub_date = parse_date(entry)
            if pub_date and pub_date < cutoff:
                continue

            title   = strip_html(entry.get("title", ""))
            summary = strip_html(entry.get("summary", "") or entry.get("description", ""))
            if len(summary) > 1000:
                summary = summary[:1000]

            articles.append({
                "source":    source,
                "title":     title,
                "url":       link,
                "summary":   summary,
                "published": pub_date.strftime("%Y-%m-%d") if pub_date else None,
            })
            seen_urls.add(link)
            count += 1

        print(f"{count} articles")

    print(f"\n{len(articles)} total articles from {len(FEEDS)} feeds")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(articles, f, indent=2, ensure_ascii=False)
    print(f"Saved -> {OUT_PATH}  ({OUT_PATH.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
