#!/usr/bin/env python3
"""Fetch candidate IGP/canine-sport news via Google News RSS.

Adds new items incrementally to data/news.json with status="pending"
so curated entries are never overwritten.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import subprocess
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

NEWS_PATH = Path("data/news.json")
MAX_PER_FEED = 15
MIN_DATE = "2025-01-01"
MIN_DATE = "2025-01-01"

FEEDS = [
    {
        "lang": "en",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('(IGP OR WUSV OR FCI OR "e-collar" OR "shock collar") dog ban OR regulation when:365d')
        + "&hl=en&gl=US&ceid=US:en",
    },
    {
        "lang": "es",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('("collar eléctrico" OR "collares eléctricos" OR "collar de pinchos") perros prohibido OR ley when:365d')
        + "&hl=es-419&gl=AR&ceid=AR:es-419",
    },
    {
        "lang": "es",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('("Federación Cinológica" OR "Ovejero Alemán" OR "bienestar animal" canes) reglamento OR protocolo when:365d')
        + "&hl=es-419&gl=AR&ceid=AR:es-419",
    },
    {
        "lang": "en",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('(IGP OR Schutzhund) (dog OR FCI OR WUSV OR USCA OR championship OR rules) when:365d')
        + "&hl=en&gl=US&ceid=US:en",
    },
    {
        "lang": "es",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('(IGP OR Schutzhund) (perros OR adiestramiento OR reglamento OR campeonato OR FCI OR WUSV) when:365d')
        + "&hl=es-419&gl=AR&ceid=AR:es-419",
    },
]

ALLOWLIST = re.compile(
    r"reglament|regulation|rule|prohib|ban|collar|e-collar|pincho|prong|ahogo|choke|"
    r"sanci[oó]n|sanction|bienestar|welfare|resoluci[oó]n|ley|law|multa|fine|"
    r"\bfci\b|\bwusv\b|\bigp\b|\badrk\b|\brsv2000\b|\bfmbb\b|\bifr\b|\bpoa\b|\bfca\b",
    re.I,
)

BLOCKLIST = re.compile(
    r"seminario|seminar|curso|course|webinar|youtube|comunicado a socios|"
    r"arancel|grooming|peluquer[ií]a|vacuna|pulga|garrapata|juguete|comida para perros|recargable|alcance \d+|ip67|comprar|oferta|amazon|mercadolibre|spacex|openai|anthropic|nasdaq|nyse|sebi|sismo|temblor|geof[ií]sico|cochinillo|malawi|v[oó]ley|hortofrut[ií]colas|newsbreak",
    re.I,
)


def strip_html(text: str) -> str:
    clean = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    return re.sub(r"\s+", " ", clean).strip()


def make_id(link: str) -> str:
    return "rss-" + hashlib.sha1(link.encode("utf-8")).hexdigest()[:12]


def parse_date(raw: str | None) -> str:
    if not raw:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        return parsedate_to_datetime(raw).strftime("%Y-%m-%d")
    except Exception:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def fetch_feed(url: str, lang: str) -> list[dict]:
    res = subprocess.run(
        ["curl", "-fsSL", "--max-time", "20", "-A", "Mozilla/5.0 (compatible; IGPNewsBot/1.0)", url],
        capture_output=True,
        check=True,
    )
    xml_data = res.stdout

    root = ET.fromstring(xml_data)
    items = []
    for node in root.findall("./channel/item")[:MAX_PER_FEED]:
        title = strip_html(node.findtext("title") or "")
        link = (node.findtext("link") or "").strip()
        desc = strip_html(node.findtext("description") or "")
        source = strip_html(node.findtext("source") or "Google News")
        pub_date = parse_date(node.findtext("pubDate"))

        if not title or not link or pub_date < MIN_DATE:
            continue

        haystack = f"{title} {desc}"
        if BLOCKLIST.search(haystack) or not ALLOWLIST.search(haystack):
            continue

        items.append(
            {
                "id": make_id(link),
                "date": pub_date,
                "source": source,
                "link": link,
                "lang": lang,
                "status": "pending",
                "title": {"es": title, "en": title},
                "summary": {"es": desc, "en": desc},
                "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
        )
    return items


def load_news() -> tuple[dict | list, list]:
    data = json.loads(NEWS_PATH.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data, data
    key = "news" if "news" in data else "items"
    return data, data.setdefault(key, [])


def main() -> None:
    root, existing = load_news()
    seen_ids = {x.get("id") for x in existing if x.get("id")}
    seen_links = {x.get("link") for x in existing if x.get("link")}

    added = 0
    for feed in FEEDS:
        try:
            candidates = fetch_feed(feed["url"], feed["lang"])
        except Exception as exc:
            print(f"WARN feed ({feed['lang']}): {exc}")
            continue

        for item in candidates:
            if item["id"] in seen_ids or item["link"] in seen_links:
                continue
            existing.append(item)
            seen_ids.add(item["id"])
            seen_links.add(item["link"])
            added += 1
            print(f"+ [{item['date']}] ({item['source']}) {item['title']['es']}")

    if added:
        NEWS_PATH.write_text(
            json.dumps(root, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    print(f"\nOK: {added} candidatas nuevas agregadas con status='pending'.")


if __name__ == "__main__":
    main()
