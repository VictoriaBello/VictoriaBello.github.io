from scripts.common.events import upsert_event_record
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import requests

SEARCH_URL = "https://www.caniva.com/search"
API_URL = "https://www.caniva.com/api/event"
HEADERS_BASE = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
}


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")[:70]


def parse_date_iso(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        return ""
    if re.match(r"^\d{4}-\d{2}-\d{2}", raw):
        return raw[:10]
    m = re.match(r"^(\d{2})\.(\d{2})\.(\d{4})", raw)
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    return ""


def fetch_upcoming_events(max_pages: int = 3, scope: int = 20) -> List[Dict[str, Any]]:
    session = requests.Session()
    session.get(SEARCH_URL, headers=HEADERS_BASE, timeout=20)
    api_headers = {
        **HEADERS_BASE,
        "Accept": "application/json, text/plain, */*",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": SEARCH_URL,
    }

    collected: List[Dict[str, Any]] = []
    seen_ids = set()
    today_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    for page in range(max_pages):
        params = {
            "name": "",
            "start": "",
            "end": "",
            "place": "",
            "zipcode": "",
            "proximity": "50",
            "startUp": "true",
            "eventsPage": str(page),
            "eventsScope": str(scope),
            "eventsSorting": "dateStart.asc",
            "archiveSorting": "dateStart.desc",
            "category[]": "working_dog",
            "archivePage": "0",
            "archiveScope": "1",
        }
        r = session.get(API_URL, params=params, headers=api_headers, timeout=20)
        if r.status_code != 200:
            break

        data = r.json()
        events = data.get("unreleased", {}).get("events", [])
        if not events:
            break

        for ev in events:
            title = (ev.get("name") or ev.get("title") or "").strip()
            date_list = ev.get("date") or []
            raw_start = (date_list[0].get("start") if date_list else "") or ev.get("dateStart") or ""
            raw_end = (date_list[-1].get("end") if date_list else "") or ev.get("dateEnd") or raw_start
            start_date = parse_date_iso(raw_start)
            end_date = parse_date_iso(raw_end) or start_date
            link = (ev.get("link") or "").rstrip("/")

            if not link and ev.get("_id"):
                link = f"https://www.caniva.com/event/{ev['_id']}"

            if not title or not start_date or not link:
                continue
            if start_date < today_iso:
                continue

            ev_id = f"caniva-{slugify(title)}-{start_date}"
            if ev_id in seen_ids:
                continue
            seen_ids.add(ev_id)

            country = (ev.get("country") or ev.get("countryCode") or "").upper() or "INT"
            place = (ev.get("place") or ev.get("city") or ev.get("og") or "").strip()
            location_str = f"{place}, {country}".strip(", ") if place else country

            collected.append({
                "id": ev_id,
                "league": "Caniva",
                "country": country,
                "type": "international",
                "color": "#C5E1A5",
                "startDate": start_date,
                "endDate": end_date,
                "location": {
                    "es": location_str,
                    "en": location_str,
                },
                "title": {
                    "es": title,
                    "en": title,
                },
                "source": "Caniva",
                "link": link,
            })

    return collected


def merge_events(existing_path: Path, new_events: List[Dict[str, Any]]) -> int:
    existing: List[Dict[str, Any]] = []
    if existing_path.exists():
        existing = json.loads(existing_path.read_text(encoding="utf-8"))

    by_id = {ev["id"]: ev for ev in existing if "id" in ev}
    added = 0
    updated = 0
    for ev in new_events:
        if ev["id"] not in by_id:
            by_id[ev["id"]] = ev
            added += 1
        else:
            merged_ev, changed = upsert_event_record(by_id[ev["id"]], ev)
            if changed:
                by_id[ev["id"]] = merged_ev
                updated += 1

    merged = sorted(by_id.values(), key=lambda x: x.get("startDate", ""))
    existing_path.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return added


def main():
    parser = argparse.ArgumentParser(description="Fetch upcoming IGP/working_dog events from Caniva")
    parser.add_argument("--max-pages", type=int, default=3)
    parser.add_argument("--scope", type=int, default=20)
    parser.add_argument("--out", default="data/events.json")
    args = parser.parse_args()

    events = fetch_upcoming_events(max_pages=args.max_pages, scope=args.scope)
    print(f"Eventos encontrados en Caniva: {len(events)}")
    if events:
        added = merge_events(Path(args.out), events)
        print(f"Nuevos agregados a {args.out}: {added}")


if __name__ == "__main__":
    main()
