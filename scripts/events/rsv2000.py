import re

from scripts.common.events import fetch_text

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


def update_rsv2000_events(events: list[dict]) -> bool:
    changed = False
    discovered = _discover_caniva_rsv_urls()
    if discovered:
        print(f"[RSV2000 DISCOVER] {len(discovered)} eventos encontrados en Caniva.")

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
