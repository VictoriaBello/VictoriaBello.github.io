import re
import requests

from scripts.common.events import HEADERS, LEAGUE_COLORS, merge_judges, parse_generic_judges

POA_CALENDAR_URL = "https://back.clubpoa.com.ar/calendario"
POA_NEWS_URL = "https://back.clubpoa.com.ar/contenidos/ultimas-noticias"


def parse_poa_end_date(start_iso: str, info: str) -> str:
    m = re.search(r"(\d{1,2})\s*[-/]\s*(\d{1,2})(?:\s*[-/]\s*(\d{1,2}))?\s*/\s*(\d{1,2})", info or "")
    if not m:
        return start_iso
    year = start_iso[:4]
    day_end = int(m.group(3) or m.group(2))
    month = int(m.group(4))
    return f"{year}-{month:02d}-{day_end:02d}"


def update_poa_events(events: list[dict]) -> bool:
    changed = False
    try:
        r = requests.get(POA_CALENDAR_URL, headers=HEADERS, timeout=20)
        r.raise_for_status()
        data = r.json()
    except Exception as exc:
        print(f"[ERR POA CALENDAR] {exc}")
        return False

    by_id = {e.get("id"): e for e in events}
    for x in data:
        info = x.get("informacion") or ""
        if "estructur" in info.lower():
            continue
        start = (x.get("fecha") or "")[:10]
        if not start or start < "2026-01-01":
            continue
        title = (x.get("content") or "").strip()
        if not title:
            continue

        ev_id = f"poa-{x.get('id', 'ev')}-{start[:4]}"
        if "FINAL" in title.upper() and f"poa-final-{start[:4]}" in by_id:
            ev_id = f"poa-final-{start[:4]}"

        end = parse_poa_end_date(start, info)
        judges = parse_generic_judges(info)

        if ev_id in by_id:
            ev = by_id[ev_id]
            ev_updated = merge_judges(ev, judges)
            if end > ev.get("endDate", ""):
                ev["endDate"] = end
                ev_updated = True
            if ev_updated:
                changed = True
                print(f"[POA EVENT UPDATED] {ev_id}")
            continue

        new_ev = {
            "id": ev_id,
            "league": "POA",
            "country": "AR",
            "type": "national",
            "color": LEAGUE_COLORS["POA"],
            "startDate": start,
            "endDate": end,
            "location": {"es": "Argentina", "en": "Argentina"},
            "title": {"es": title, "en": title},
            "source": "POA",
            "link": "https://clubpoa.com.ar/calendario",
        }
        if judges:
            new_ev["judges"] = judges
        events.append(new_ev)
        by_id[ev_id] = new_ev
        changed = True
        print(f"[POA EVENT ADDED] {ev_id}: {title}")
    return changed


def update_poa_news(news: list[dict]) -> bool:
    changed = False
    try:
        r = requests.get(POA_NEWS_URL, headers=HEADERS, timeout=20)
        r.raise_for_status()
        data = r.json()
    except Exception as exc:
        print(f"[ERR POA NEWS] {exc}")
        return False

    existing_ids = {n.get("id") for n in news}
    exclude_ids = {"poa-news-368", "poa-news-370"}
    keywords = ("igp", "adiestramiento", "sieger", "bh", "rastro", "obediencia")

    for item in data:
        titulo = (item.get("titulo") or "").strip()
        extracto = (item.get("extracto") or "").strip()
        blob = (titulo + " " + extracto).lower()
        if not any(k in blob for k in keywords):
            continue
        nid = f"poa-news-{item.get('id')}"
        if nid in existing_ids or nid in exclude_ids:
            continue
        n_date = (item.get("desde") or item.get("created_at") or "")[:10]
        if n_date < "2025-01-01":
            continue
        news.append({
            "id": nid,
            "date": n_date,
            "category": {"es": "Nacional", "en": "National"},
            "title": {"es": titulo, "en": titulo},
            "summary": {"es": extracto or titulo, "en": extracto or titulo},
            "source": "Club POA",
            "link": item.get("url") or "https://clubpoa.com.ar/",
        })
        existing_ids.add(nid)
        changed = True
        print(f"[POA NEWS ADDED] {nid}: {titulo}")
    return changed


def upsert_poa_events(events: list[dict], new_events: list[dict]) -> bool:
    from scripts.common.events import upsert_event_record

    by_id = {ev["id"]: ev for ev in events if ev.get("id")}
    changed = False
    for ev in new_events:
        ev_id = ev.get("id")
        if not ev_id:
            continue
        if ev_id not in by_id:
            events.append(ev)
            by_id[ev_id] = ev
            changed = True
        else:
            merged, did_change = upsert_event_record(by_id[ev_id], ev)
            if did_change:
                idx = events.index(by_id[ev_id])
                events[idx] = merged
                by_id[ev_id] = merged
                changed = True
    return changed
