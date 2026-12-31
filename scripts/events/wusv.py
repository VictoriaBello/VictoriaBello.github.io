import re
from datetime import date
from typing import Any

from scripts.common.events import clean_judges, fetch_text, merge_judges, upsert_event_record

WUSV_PAGES = [
    {
        "id": "wusv-wm-ip-2027",
        "url": "https://www.wusv.org/en/events/wusv-world-championship",
        "title": {
            "es": "Campeonato Mundial WUSV IP 2027",
            "en": "WUSV World Championship IP 2027",
        },
        "default_location": {"es": "Polonia", "en": "Poland"},
    },
    {
        "id": "wusv-universal-2027",
        "url": "https://www.wusv.org/en/events/wusv-universal-sieger-competition",
        "title": {
            "es": "Campeonato Mundial WUSV Universal 2027",
            "en": "WUSV World Championship Universal 2027",
        },
        "default_location": {"es": "Italia", "en": "Italy"},
    },
]

EN_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4,
    "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
    "mai": 5, "märz": 3, "oktober": 10, "dezember": 12,
}


def parse_wusv_judges(text: str) -> dict | None:
    patterns = {
        "head": r"Oberrichter(?:/\s*Head Judge)?:?\s*(NN|[^/\n]+?\([A-Za-z]+\))",
        "tracking": r"Fährten(?:aufsicht|beauftragter)(?:/\s*Tracking Commissioner)?:?\s*(NN|[^/\n]+?\([A-Za-z]+\))",
        "a": r"Abteilung(?:/\s*Section)?\s*A(?:\s*/\s*Section A)?:?\s*(NN|[^/\n]+?\([A-Za-z]+\))",
        "b": r"Abteilung(?:/\s*Section)?\s*B(?:\s*/\s*Section B)?:?\s*(NN|[^/\n]+?\([A-Za-z]+\))",
        "c": r"Abteilung(?:/\s*Section)?\s*C(?:\s*/\s*Section C)?:?\s*(NN|[^/\n]+?\([A-Za-z]+\))",
    }
    judges = {}
    for key, pat in patterns.items():
        m = re.search(pat, text)
        if m:
            judges[key] = m.group(1).strip()
    return clean_judges(judges)


def _parse_wusv_dates(text: str) -> tuple[str | None, str | None]:
    # "11.10. – 17.10.2027"
    m = re.search(r"(\d{1,2})\.(\d{1,2})\.\s*[–\-]\s*(\d{1,2})\.(\d{1,2})\.(\d{4})", text)
    if m:
        d1, m1, d2, m2, y = map(int, m.groups())
        return f"{y:04d}-{m1:02d}-{d1:02d}", f"{y:04d}-{m2:02d}-{d2:02d}"
    # "04.Mai bis 09. Mai 2027"
    m = re.search(r"(\d{1,2})\.\s*([A-Za-zäöü]+)\s+bis\s+(\d{1,2})\.\s*([A-Za-zäöü]+)\s+(\d{4})", text, re.I)
    if m:
        d1, mo1, d2, mo2, y = m.groups()
        n1, n2 = EN_MONTHS.get(mo1.lower()), EN_MONTHS.get(mo2.lower())
        if n1 and n2:
            return f"{int(y):04d}-{n1:02d}-{int(d1):02d}", f"{int(y):04d}-{n2:02d}-{int(d2):02d}"
    return None, None


def _parse_wusv_venue(text: str) -> str | None:
    m = re.search(
        r"(?:Austragungsort|Veranstaltungsort)\s*/\s*Venue:\s*(.+?)\s*(?:Ansprechpartner|Point of Contact|Die folgenden|Oberrichter|Das Startgeld)",
        text,
        re.I,
    )
    if not m:
        return None
    venue = re.sub(r"^Stadion:\s*", "", m.group(1).strip(), flags=re.I)
    return re.sub(r"\s+", " ", venue).strip(" ,;-")


def discover_wusv_events() -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for cfg in WUSV_PAGES:
        try:
            text = fetch_text(cfg["url"])
        except Exception as exc:
            print(f"[ERR WUSV DISCOVER] {cfg['id']}: {exc}")
            continue
        start_date, end_date = _parse_wusv_dates(text)
        venue = _parse_wusv_venue(text)
        judges = parse_wusv_judges(text)
        ev: dict[str, Any] = {
            "id": cfg["id"],
            "league": "WUSV",
            "title": cfg["title"],
            "location": {"es": venue, "en": venue} if venue else cfg["default_location"],
            "source": "WUSV",
            "link": cfg["url"],
        }
        if start_date:
            ev["date"] = start_date
        if end_date:
            ev["endDate"] = end_date
        if judges:
            ev["judges"] = judges
        found.append(ev)
    return found


def update_wusv_judges(events: list[dict]) -> bool:
    today = date.today().isoformat()
    changed = upsert_wusv_events(events, discover_wusv_events())
    for ev in events:
        if ev.get("endDate", "") < today or not ev.get("link"):
            continue
        if ev.get("league") == "WUSV" and "wusv.org" in ev["link"]:
            try:
                text = fetch_text(ev["link"])
                if merge_judges(ev, parse_wusv_judges(text)):
                    changed = True
                    print(f"[WUSV JUDGES UPDATED] {ev['id']}")
            except Exception as exc:
                print(f"[ERR WUSV] {ev['id']}: {exc}")
    return changed


def upsert_wusv_events(events: list[dict], new_events: list[dict]) -> bool:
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
