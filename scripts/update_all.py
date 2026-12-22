import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

EVENTS_PATH = Path("data/events.json")
NEWS_PATH = Path("data/news.json")
RESULTS_PATH = Path("data/results.json")
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

POA_CALENDAR_URL = "https://back.clubpoa.com.ar/calendario"
POA_NEWS_URL = "https://back.clubpoa.com.ar/contenidos/ultimas-noticias"
FCI_CHAMPIONSHIPS_URL = "https://www.fci.be/schedules/championships.aspx"
FCI_RESULTS_URL = "https://www.fci.be/Results/SearchResults.aspx?type=1"
COAPA_URL = "https://coapa.org/"
OVEMAN_URL = "https://oveman.cl/"
RSV2000_WM_URL = "https://www.rsv2000.de/rsv-weltmeisterschaft-2026/"

LEAGUE_COLORS = {
    "POA": "#A8D5BA",
    "RSV2000": "#B8D4E3",
    "WUSV": "#F4C2C2",
    "FCI": "#E6E6FA",
    "FMBB": "#FFDEB4",
    "CBKC": "#FFE5B4",
    "CHILCOA": "#D4E6F1",
    "COAPA": "#E8DAEF",
}


def fetch_text(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    return " ".join(soup.get_text(" ", strip=True).split())


def clean_judges(judges: dict | None) -> dict | None:
    if not judges:
        return None
    cleaned = {}
    for k, v in judges.items():
        if not v:
            continue
        val = str(v).strip()
        if val.lower() in ("a confirmar", "tba", "tbd", "pendiente", "-", "none", "nn"):
            continue
        cleaned[k] = val
    return cleaned if cleaned else None


def merge_judges(ev: dict, new_judges: dict | None) -> bool:
    if not new_judges:
        return False
    merged = dict(ev.get("judges") or {})
    merged.update(new_judges)
    merged = clean_judges(merged)
    if merged and merged != ev.get("judges"):
        ev["judges"] = merged
        return True
    return False


def parse_wusv_judges(text: str) -> dict | None:
    patterns = {
        "head": r"Oberrichter(?:/\s*Head Judge)?:?\s*(NN|[^/]+?\([A-Za-z]+\))",
        "tracking": r"Fährten(?:aufsicht|beauftragter)(?:/\s*Tracking Commissioner)?:?\s*(NN|[^/]+?\([A-Za-z]+\))",
        "a": r"Abteilung(?:/\s*Section)?\s*A(?:\s*/\s*Section A)?:?\s*(NN|[^/]+?\([A-Za-z]+\))",
        "b": r"Abteilung(?:/\s*Section)?\s*B(?:\s*/\s*Section B)?:?\s*(NN|[^/]+?\([A-Za-z]+\))",
        "c": r"Abteilung(?:/\s*Section)?\s*C(?:\s*/\s*Section C)?:?\s*(NN|[^/]+?\([A-Za-z]+\))",
    }
    judges = {}
    for key, pat in patterns.items():
        m = re.search(pat, text)
        if m:
            judges[key] = m.group(1).strip()
    return clean_judges(judges)


def parse_poa_end_date(start_iso: str, info: str) -> str:
    m = re.search(r"(\d{1,2})\s*[-/]\s*(\d{1,2})(?:\s*[-/]\s*(\d{1,2}))?\s*/\s*(\d{1,2})", info or "")
    if not m:
        return start_iso
    year = start_iso[:4]
    day_end = int(m.group(3) or m.group(2))
    month = int(m.group(4))
    return f"{year}-{month:02d}-{day_end:02d}"


def parse_generic_judges(text: str) -> dict | None:
    if not text:
        return None
    m = re.search(
        r"(?:juez|jueces|ju[ií]z|ju[ií]zes|[aá]rbitro|[aá]rbitros|judge|judges)\s*[:\-]\s*([^\n\r|;]+?)(?=\s+(?:localiza[cç][aã]o|data|fecha|superintendente|modalidades|close|doc-|\d{1,2}\s+de\s+|$))",
        text,
        flags=re.IGNORECASE,
    )
    if not m:
        return None
    raw = m.group(1).strip(" .,-")
    return clean_judges({"head": raw}) if raw else None


def update_wusv_judges(events: list[dict]) -> bool:
    today = date.today().isoformat()
    changed = False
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


def update_cbkc_events(events: list[dict]) -> bool:
    changed = False
    for ev in events:
        if ev.get("league") != "CBKC" or not ev.get("link"):
            continue
        if "cnacbkc.com.br" not in ev["link"]:
            continue
        try:
            text = fetch_text(ev["link"])
            m = re.search(r"Ju[ií]zes:\s*(.+?)\s*(?:Figurantes:|Inscri[cç][õo]es|Valores|Prazo)", text, re.I)
            if not m:
                print(f"[CBKC CHECK] {ev['id']}: sin bloque Juízes.")
                continue
            raw = m.group(1).strip(" .;")
            if "," in raw or ";" in raw:
                names = [n.strip(" .;") for n in re.split(r"[,;]", raw) if n.strip(" .;")]
            else:
                names = [raw]
            if names and ev.get("judges") != names:
                ev["judges"] = names
                changed = True
                print(f"[CBKC JUDGES UPDATED] {ev['id']}: {names}")
        except Exception as exc:
            print(f"[ERR CBKC] {ev['id']}: {exc}")
    return changed


def update_coapa_events(events: list[dict]) -> bool:
    try:
        text = fetch_text(COAPA_URL)
        print(f"[COAPA CHECK] HTTP 200 | {len(text)} chars en home.")
    except Exception as exc:
        print(f"[ERR COAPA] {exc}")
    return False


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


def check_fci_championships() -> None:
    try:
        r = requests.get(FCI_CHAMPIONSHIPS_URL, headers=HEADERS, timeout=20)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        count = 0
        for a in soup.find_all("a", href=True):
            text = " ".join(a.get_text(" ", strip=True).split())
            href = urljoin(FCI_CHAMPIONSHIPS_URL, a["href"])
            if any(k in text.lower() or k in href.lower() for k in ("igp", "working", "utility", "tracking", "2026", "2027")):
                count += 1
        print(f"[FCI CHECK] {count} links de campeonatos detectados.")
    except Exception as exc:
        print(f"[ERR FCI CHAMPIONSHIPS] {exc}")


def check_fci_results(year: str) -> None:
    try:
        s = requests.Session()
        r = s.get(FCI_RESULTS_URL, headers=HEADERS, timeout=20)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")

        def hidden(name: str) -> str:
            el = soup.find("input", {"name": name})
            return el.get("value", "") if el else ""

        payload = {
            "__EVENTTARGET": "ctl00$ContentPlaceHolder1$AnneeDropDownList",
            "__EVENTARGUMENT": "",
            "__LASTFOCUS": "",
            "__VIEWSTATE": hidden("__VIEWSTATE"),
            "__VIEWSTATEGENERATOR": hidden("__VIEWSTATEGENERATOR"),
            "__EVENTVALIDATION": hidden("__EVENTVALIDATION"),
            "ctl00$ContentPlaceHolder1$AnneeDropDownList": year,
        }
        r2 = s.post(FCI_RESULTS_URL, data=payload, headers=HEADERS, timeout=25)
        r2.raise_for_status()
        s2 = BeautifulSoup(r2.text, "html.parser")
        tables = [t for t in s2.find_all("table") if len(t.find_all("tr")) > 3]
        print(f"[FCI RESULTS {year}] HTTP {r2.status_code} | {len(tables)} tablas con datos.")
    except Exception as exc:
        print(f"[ERR FCI RESULTS {year}] {exc}")


def check_oveman() -> None:
    try:
        text = fetch_text(OVEMAN_URL)
        hits = len(re.findall(r"adiestramiento|chilcoa|coapa", text, flags=re.I))
        print(f"[OVEMAN CHECK] HTTP 200 | {hits} menciones de adiestramiento/CHILCOA/COAPA.")
    except Exception as exc:
        print(f"[ERR OVEMAN] {exc}")


CANIVA_RSV_SEARCH_URL = (
    "https://www.caniva.com/search?name=&start=&end=&place=&zipcode=&proximity=50"
    "&startUp=true&eventsPage=0&eventsScope=20&eventsSorting=dateStart.asc"
    "&archiveSorting=dateStart.desc&clubs%5B%5D=46"
)


def _extract_caniva_judges(text: str) -> list[str]:
    m = re.search(
        r"Richter und Helfer\s*(.+?)(?:Schutzdiensthelfer|Ergebnisse sind nur|\d{2}\.\+\d{2}\.\d{2}|$)",
        text,
        re.I,
    )
    if not m:
        return []
    block = m.group(1)
    names = re.findall(
        r"(?:Leistungsrichter|Richter)\s+([A-ZÄÖÜa-zäöüß\-\s]+?)\s+(?:"
        r"Deutschland|Österreich|Schweiz|Polen|Russland|Schweden|Frankreich|USA|"
        r"Belgien|Niederlande|Italien|Tschechien|Ungarn|Dänemark|Norwegen|Spanien|"
        r"Brasilien|Argentinien|Chile|Großbritannien|Finnland"
        r")",
        block,
    )
    return list(dict.fromkeys(n.strip() for n in names if n.strip()))


def _discover_caniva_rsv_urls() -> list[str]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("[RSV2000] Playwright no instalado; se usan solo links ya cargados en events.json.")
        return []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(CANIVA_RSV_SEARCH_URL, wait_until="domcontentloaded", timeout=60000)
            try:
                page.get_by_role("button", name="Accept").click(timeout=5000)
            except Exception:
                pass
            page.wait_for_selector("a[href*=\"/event/\"]", timeout=30000)
            hrefs = {
                a.get_attribute("href")
                for a in page.locator("a[href*=\"/event/\"]").all()
                if a.get_attribute("href")
            }
            browser.close()
        return sorted(h.split("/result")[0] for h in hrefs if "caniva.com/event/" in h)
    except Exception as exc:
        print(f"[ERR RSV2000 DISCOVER] {exc}")
        return []


def update_rsv2000_events(events: list[dict]) -> bool:
    changed = False
    discovered = _discover_caniva_rsv_urls()
    if discovered:
        print(f"[RSV2000 DISCOVER] {len(discovered)} eventos encontrados en Caniva.")

    # Indexar URLs descubiertas por /event/<id>/
    by_event_id: dict[str, str] = {}
    for url in discovered:
        m = re.search(r"/event/(\d+)/", url)
        if m:
            by_event_id[m.group(1)] = url

    for ev in events:
        if ev.get("league") != "RSV2000":
            continue
        link = str(ev.get("link", ""))
        m = re.search(r"/event/(\d+)/", link)
        url = by_event_id.get(m.group(1), link) if m else ""
        if not url and "wm" in str(ev.get("id", "")).lower() and "2026" in str(ev.get("id", "")):
            url = "https://rsv2000.caniva.com/event/22018/01--04-10-2026-I-RSV-WM-f%C3%BCr-Deutsche---und-Belgische-Sch%C3%A4ferhunde/"
        if not url or "caniva.com/event/" not in url:
            continue
        try:
            text = fetch_text(url)
            names = _extract_caniva_judges(text)
            if names and ev.get("judges") != names:
                ev["judges"] = names
                changed = True
                print(f"[RSV2000 JUDGES UPDATED] {ev['id']}: {names}")
        except Exception as exc:
            print(f"[ERR RSV2000 {ev.get('id')}] {exc}")
    return changed


def main() -> None:
    events = json.loads(EVENTS_PATH.read_text(encoding="utf-8"))
    news = json.loads(NEWS_PATH.read_text(encoding="utf-8"))

    ev_changed = (
        update_wusv_judges(events)
        | update_poa_events(events)
        | update_cbkc_events(events)
        | update_rsv2000_events(events)
        | update_coapa_events(events)
    )
    nw_changed = update_poa_news(news)

    check_fci_championships()
    check_fci_results(str(date.today().year))
    check_oveman()
    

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
