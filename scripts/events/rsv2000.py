import re
from typing import Any
from urllib.parse import unquote

from scripts.common.events import fetch_text, upsert_event_record

RSV2000_WM_URL = "https://www.rsv2000.de/rsv-weltmeisterschaft-2026/"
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


def _parse_caniva_date_from_url(url: str) -> tuple[str | None, str | None]:
    slug = unquote(url.rstrip("/").split("/")[-1])
    # Ej: 01--04-10-2026-... o 13--14-02-2027-...
    m = re.search(r"(\d{2})--(\d{2})-(\d{2})-(\d{4})", slug)
    if m:
        d1, d2, mo, y = m.groups()
        return f"{y}-{mo}-{d1}", f"{y}-{mo}-{d2}"
    # Ej: 30-10-26-01-11-2026-...
    m = re.search(r"(\d{2})-(\d{2})-(\d{2})-(\d{2})-(\d{4})", slug)
    if m:
        d1, m1, d2, m2, y = m.groups()
        return f"{y}-{m1}-{d1}", f"{y}-{m2}-{d2}"
    # Ej: 15-08-2026-...
    m = re.search(r"(\d{2})-(\d{2})-(\d{4})", slug)
    if m:
        d, mo, y = m.groups()
        return f"{y}-{mo}-{d}", f"{y}-{mo}-{d}"
    return None, None


def _parse_caniva_title_from_url(url: str) -> str:
    slug = unquote(url.rstrip("/").split("/")[-1])
    slug = re.sub(r"^\d{2}(?:--\d{2})?-\d{2}-(?:\d{2}-)?\d{4}-?", "", slug)
    slug = re.sub(r"-+", " ", slug).strip(" -|")
    return slug or "RSV2000 Event"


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
            page.wait_for_selector('a[href*="/event/"]', timeout=30000)
            hrefs = {
                a.get_attribute("href")
                for a in page.locator('a[href*="/event/"]').all()
                if a.get_attribute("href")
            }
            browser.close()
        return sorted(h.split("/result")[0] for h in hrefs if "caniva.com/event/" in h)
    except Exception as exc:
        print(f"[ERR RSV2000 DISCOVER] {exc}")
        return []


def build_rsv2000_event(url: str) -> dict[str, Any] | None:
    m = re.search(r"/event/(\d+)/", url)
    if not m:
        return None
    caniva_id = m.group(1)
    start_date, end_date = _parse_caniva_date_from_url(url)
    title = _parse_caniva_title_from_url(url)
    ev: dict[str, Any] = {
        "id": f"rsv2000-caniva-{caniva_id}",
        "league": "RSV2000",
        "title": {"es": title, "en": title},
        "location": {"es": "RSV2000", "en": "RSV2000"},
        "source": "RSV2000",
        "link": url,
    }
    if start_date:
        ev["date"] = start_date
    if end_date:
        ev["endDate"] = end_date
    try:
        text = fetch_text(url)
        names = _extract_caniva_judges(text)
        if names:
            ev["judges"] = names
    except Exception as exc:
        print(f"[ERR RSV2000 {caniva_id}] {exc}")
    return ev


def update_rsv2000_events(events: list[dict]) -> bool:
    changed = False
    discovered = _discover_caniva_rsv_urls()
    if discovered:
        print(f"[RSV2000 DISCOVER] {len(discovered)} eventos encontrados en Caniva.")
        new_events = []
        for url in discovered:
            ev = build_rsv2000_event(url)
            if ev:
                new_events.append(ev)
        if upsert_rsv2000_events(events, new_events):
            changed = True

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


def upsert_rsv2000_events(events: list[dict], new_events: list[dict]) -> bool:
    by_id = {ev["id"]: ev for ev in events if ev.get("id")}
    by_link = {ev["link"]: ev for ev in events if ev.get("link")}
    changed = False
    for ev in new_events:
        ev_id = ev.get("id")
        link = ev.get("link")
        existing = by_id.get(ev_id) or by_link.get(link)
        if existing is None:
            events.append(ev)
            if ev_id:
                by_id[ev_id] = ev
            if link:
                by_link[link] = ev
            changed = True
        else:
            merged, did_change = upsert_event_record(existing, ev)
            if did_change:
                idx = events.index(existing)
                events[idx] = merged
                if existing.get("id"):
                    by_id[existing["id"]] = merged
                if existing.get("link"):
                    by_link[existing["link"]] = merged
                changed = True
    return changed
