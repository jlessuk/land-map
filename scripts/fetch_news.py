#!/usr/bin/env python3
"""
fetch_news.py
Finds mainstream national coverage of federal land — national parks,
monuments, forests, refuges, and BLM land — and writes candidate articles
(title/url/source/date only) to data/news-raw.json.

The filter is source, not keyword: routine park news rarely gets picked up
by outlets like AP or NPR, so if MAINSTREAM_OUTLETS is covering a national
park/monument/forest/refuge at all, it's usually because something notable
is happening. This replaced an earlier design built on guessing threat-type
keyword phrases ("land transfer", "grazing lease rollback", etc.), which
missed major stories whenever they were phrased differently than expected.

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

# Major national/general-audience outlets — the actual filter. Edit this
# list as your sense of "mainstream" changes; it's the main lever now.
MAINSTREAM_OUTLETS = [
    "apnews.com",
    "reuters.com",
    "nytimes.com",
    "washingtonpost.com",
    "npr.org",
    "cnn.com",
    "cbsnews.com",
    "nbcnews.com",
    "abcnews.go.com",
    "usatoday.com",
    "theguardian.com",
    "politico.com",
    "axios.com",
    "thehill.com",
]

_TAG_RE = re.compile(r"<[^>]+>")


def strip_html(s):
    return re.sub(r"\s+", " ", _TAG_RE.sub(" ", s or "")).strip()


def fetch_gdelt(cutoff):
    """One combined query: land terms, restricted to mainstream outlets."""
    domain_filter = " OR ".join(f"domainis:{d}" for d in MAINSTREAM_OUTLETS)
    query = f"{LAND_TERMS} ({domain_filter})"

    params = {
        "query": query,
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
    except Exception as e:
        print(f"    GDELT error: {e}")
        return []

    articles = []
    for a in data.get("articles", []):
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
            "source":    a.get("domain") or "unknown",
            "title":     strip_html(a.get("title", "")),
            "url":       a.get("url", ""),
            "published": pub_date.strftime("%Y-%m-%d") if pub_date else None,
            "query":     "mainstream (GDELT)",
        })
    return articles


def fetch_google_news(domain, cutoff):
    """One query per outlet — Google News RSS' site: operator only takes one domain."""
    query = f"site:{domain} {LAND_TERMS}"
    url = f"https://news.google.com/rss/search?q={quote(query)}&hl=en-US&gl=US&ceid=US:en"
    try:
        parsed = feedparser.parse(url)
    except Exception as e:
        print(f"    Google News error ({domain}): {e}")
        return []

    articles = []
    for entry in parsed.entries:
        # Strip the ?oc=5 tracking suffix; the article token itself is
        # stable, which is what dedup (D1's UNIQUE(url)) relies on.
        link = entry.get("link", "").strip().split("?")[0]
        if not link:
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

        # Google News titles are "Headline - Source Name"; prefer the
        # dedicated <source> tag when feedparser exposes it, else split.
        title  = strip_html(entry.get("title", ""))
        source = None
        src_field = entry.get("source")
        if isinstance(src_field, dict):
            source = src_field.get("title")
        if not source and " - " in title:
            title, source = title.rsplit(" - ", 1)

        articles.append({
            "source":    source or "Google News",
            "title":     title,
            "url":       link,
            "published": pub_date.strftime("%Y-%m-%d") if pub_date else None,
            "query":     query,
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
        for a in new_articles:
            if not a["url"] or a["url"] in seen_urls:
                continue
            seen_urls.add(a["url"])
            articles.append(a)

    print("GDELT (one combined query across all outlets)...")
    add_all(fetch_gdelt(cutoff))
    print(f"  {len(articles)} articles so far")

    for i, domain in enumerate(MAINSTREAM_OUTLETS):
        print(f"  [{i+1}/{len(MAINSTREAM_OUTLETS)}] Google News: site:{domain}")
        before = len(articles)
        add_all(fetch_google_news(domain, cutoff))
        print(f"    +{len(articles) - before} new")

    print(f"\n{len(articles)} total candidate articles from {len(MAINSTREAM_OUTLETS)} outlets")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(articles, f, indent=2, ensure_ascii=False)
    print(f"Saved -> {OUT_PATH}  ({OUT_PATH.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
