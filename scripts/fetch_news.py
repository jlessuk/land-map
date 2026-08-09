#!/usr/bin/env python3
"""
fetch_news.py
Searches GDELT and Google News RSS for public-lands threat keywords and
writes candidate articles (title/url/source/date only) to data/news-raw.json.

This is discovery only — no scraping, no summaries. Matching a candidate to
a specific land unit and writing its summary happens in the review UI, by a
human who reads the actual article.

Usage:
    scripts/venv/Scripts/python.exe scripts/fetch_news.py [--days 3]
"""

import json
import re
import time
import argparse
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote

import feedparser
import requests

ROOT     = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "news-raw.json"

GDELT_URL       = "https://api.gdeltproject.org/api/v2/doc/doc"
GDELT_DELAY_SEC = 5  # GDELT asks for at most one request every 5 seconds

# Threat-type search queries, run against both GDELT and Google News RSS.
# Not tied to any fixed outlet list — these search the open web.
QUERY_TERMS = [
    # Land disposal / transfer
    '"public land sale"',
    '"land transfer" BLM',
    '"land exchange" (BLM OR "Forest Service")',
    # Extraction / leasing
    '"oil and gas lease" (BLM OR "public land")',
    '"mining claim" (wilderness OR "national forest")',
    "grazing lease rollback",
    # Plan / policy rollback
    '"resource management plan"',
    '"land use plan" BLM',
    '"forest plan" rollback',
    '"wilderness study area"',
    # Designation changes
    '"national monument" (shrink OR reduce OR rescind)',
    '"wilderness" rider',
    '"roadless rule"',
    # Budget / staffing
    '"Forest Service" (layoffs OR "budget cut" OR staffing)',
    '"National Park Service" (understaffed OR "budget cut")',
]

_TAG_RE = re.compile(r"<[^>]+>")


def strip_html(s):
    return re.sub(r"\s+", " ", _TAG_RE.sub(" ", s or "")).strip()


def fetch_gdelt(query, cutoff):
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
            "query":     query,
        })
    return articles


def fetch_google_news(query, cutoff):
    url = f"https://news.google.com/rss/search?q={quote(query)}&hl=en-US&gl=US&ceid=US:en"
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

    for i, query in enumerate(QUERY_TERMS):
        print(f"  [{i+1}/{len(QUERY_TERMS)}] {query}")

        gdelt_articles = fetch_gdelt(query, cutoff)
        print(f"    GDELT: {len(gdelt_articles)} articles")
        time.sleep(GDELT_DELAY_SEC)

        google_articles = fetch_google_news(query, cutoff)
        print(f"    Google News: {len(google_articles)} articles")

        for a in gdelt_articles + google_articles:
            if not a["url"] or a["url"] in seen_urls:
                continue
            seen_urls.add(a["url"])
            articles.append(a)

    print(f"\n{len(articles)} total candidate articles from {len(QUERY_TERMS)} queries")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(articles, f, indent=2, ensure_ascii=False)
    print(f"Saved -> {OUT_PATH}  ({OUT_PATH.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
