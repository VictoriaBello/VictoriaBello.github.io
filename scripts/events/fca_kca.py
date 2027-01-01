from __future__ import annotations

from typing import Any
import requests
from bs4 import BeautifulSoup

from scripts.common.events import HEADERS, upsert_event_record

FCA_EVENTS_URL = "http://www.fca.org.ar/"
KCA_NEWS_URL = "https://kennelclubargentino.org.ar/"


def fetch_fca_kca_events(timeout: int = 15) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for source, url in (("fca", FCA_EVENTS_URL), ("kca", KCA_NEWS_URL)):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=timeout)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
            for a in soup.find_all("a", href=True):
                title = " ".join(a.get_text(" ", strip=True).split())
                if any(k in title.lower() for k in ("igp", "rci", "calendario", "exposicion", "exposición", "prueba")):
                    events.append(
                        {
                            "source": source,
                            "title": title,
                            "url": a["href"],
                        }
                    )
        except Exception as exc:
            print(f"[WARN {source.upper()} EVENTS] {exc}")
    return events


def update_fca_kca_events(events_path: str = "data/events.json") -> int:
    import json
    from pathlib import Path

    path = Path(events_path)
    existing_list = json.loads(path.read_text()) if path.exists() else []
    by_key = {
        (e.get("source"), e.get("title"), e.get("url")): i
        for i, e in enumerate(existing_list)
    }
    changed_count = 0
    for item in fetch_fca_kca_events():
        key = (item.get("source"), item.get("title"), item.get("url"))
        if key in by_key:
            merged, changed = upsert_event_record(existing_list[by_key[key]], item)
            if changed:
                existing_list[by_key[key]] = merged
                changed_count += 1
        else:
            existing_list.append(item)
            by_key[key] = len(existing_list) - 1
            changed_count += 1
    if changed_count:
        path.write_text(json.dumps(existing_list, ensure_ascii=False, indent=2) + "\n")
    return changed_count
