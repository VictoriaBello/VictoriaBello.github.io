import json
import re
from datetime import date
from pathlib import Path
import requests
from bs4 import BeautifulSoup

EVENTS_PATH = Path("data/events.json")
NEWS_PATH = Path("data/news.json")
HEADERS = {"User-Agent": "Mozilla/5.0"}

POA_CALENDAR_URL = "https://back.clubpoa.com.ar/calendario"
POA_NEWS_URL = "https://back.clubpoa.com.ar/contenidos/ultimas-noticias"

LEAGUE_COLORS = {
    "POA": "#A8D5BA",
    "RSV2000": "#B8D4E3",
    "WUSV": "#F4C2C2",
    "FCI": "#E6E6FA",
    "FMBB": "#FFDEB4",
}

def fetch_text(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    return " ".join(soup.get_text(" ", strip=True).split())

def parse_wusv_judges(text: str) -> dict | None:
    patterns = {
        "head": r"Oberrichter(?:/\s*Head Judge)?:?\s*([^/]+?\([A-Za-z]+\))",
        "tracking": r"Fährten(?:aufsicht|beauftragter)(?:/\s*Tracking Commissioner)?:?\s*(NN|[^/]+?\([A-Za-z]+\))",
        "a": r"Abteilung(?:/\s*Section)?\s*A(?:\s*/\s*Section A)?:?\s*([^/]+?\([A-Za-z]+\))",
        "b": r"Abteilung(?:/\s*Section)?\s*B(?:\s*/\s*Section B)?:?\s*([^/]+?\([A-Za-z]+\))",
        "c": r"Abteilung(?:/\s*Section)?\s*C(?:\s*/\s*Section C)?:?\s*([^/]+?\([A-Za-z]+\))",
    }
    judges = {}
    for key, pat in patterns.items():
        m = re.search(pat, text)
        if m:
            judges[key] = m.group(1).strip()
    return judges if judges else None

def parse_poa_end_date(start_iso: str, info: str) -> str:
    m = re.search(r"(\d{1,2})\s*[-/]\s*(\d{1,2})(?:\s*[-/]\s*(\d{1,2}))?\s*/\s*(\d{1,2})", info or "")
    if not m:
        return start_iso
    year = start_iso[:4]
    day_end = int(m.group(3) or m.group(2))
    month = int(m.group(4))
    return f"{year}-{month:02d}-{day_end:02d}"

def update_wusv_judges(events: list[dict]) -> bool:
    today = date.today().isoformat()
    changed = False
    for ev in events:
        if ev.get("endDate", "") < today or not ev.get("link"):
            continue
        if ev.get("league") == "WUSV" and "wusv.org" in ev["link"]:
            try:
                text = fetch_text(ev["link"])
                new_judges = parse_wusv_judges(text)
                if new_judges and new_judges != ev.get("judges"):
                    ev["judges"] = new_judges
                    changed = True
                    print(f"[WUSV JUDGES UPDATED] {ev['id']}")
            except Exception as exc:
                print(f"[ERR WUSV] {ev['id']}: {exc}")
    return changed

def update_poa_events(events: list[dict]) -> bool:
    changed = False
    try:
        r = requests.get(POA_CALENDAR_URL, headers=HEADERS, timeout=20)
        r.raise_for_status()
        data = r.json()
    except Exception as exc:
        print(f"[ERR POA CALENDAR] {exc}")
        return False

    existing_ids = {e.get("id") for e in events}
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
        if ev_id in existing_ids:
            continue
        if "FINAL" in title.upper() and any(e.get("id") == f"poa-final-{start[:4]}" for e in events):
            continue
        end = parse_poa_end_date(start, info)
        events.append({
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
        })
        existing_ids.add(ev_id)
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

def main() -> None:
    events = json.loads(EVENTS_PATH.read_text(encoding="utf-8"))
    news = json.loads(NEWS_PATH.read_text(encoding="utf-8"))

    ev_changed = update_wusv_judges(events) | update_poa_events(events)
    nw_changed = update_poa_news(news)

    if ev_changed:
        events.sort(key=lambda r: r.get("startDate", ""))
        EVENTS_PATH.write_text(json.dumps(events, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("data/events.json actualizado.")
    if nw_changed:
        news.sort(key=lambda r: r.get("date", ""), reverse=True)
        NEWS_PATH.write_text(json.dumps(news, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("data/news.json actualizado.")
    if not ev_changed and not nw_changed:
        print("Sin novedades.")

if __name__ == "__main__":
    main()
