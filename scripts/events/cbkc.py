import re
from typing import Any

import requests
from bs4 import BeautifulSoup

from scripts.common.events import HEADERS, upsert_event_record

BASE_URL = "https://cnacbkc.com.br/app/views/"
LIST_URL = f"{BASE_URL}igp.php"
MIN_YEAR = 2025

PT_MONTHS = {
    "janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3,
    "abril": 4, "maio": 5, "junho": 6, "julho": 7,
    "agosto": 8, "setembro": 9, "outubro": 10,
    "novembro": 11, "dezembro": 12,
}


def _parse_list_date(text: str) -> str | None:
    m = re.search(r"(\d{2})-(\d{2})-(\d{4})", text or "")
    if not m:
        return None
    d, mo, y = m.groups()
    return f"{y}-{mo}-{d}"


def _parse_detail_date(text: str) -> str | None:
    m = re.search(
        r"Data:\s*(\d{1,2})(?:\s*(?:a|e|-)\s*\d{1,2})?\s*de\s*([a-zç]+)\s*de\s*(\d{4})",
        text or "",
        re.I,
    )
    if m:
        day, mo_name, year = int(m.group(1)), m.group(2).lower(), int(m.group(3))
        mo = PT_MONTHS.get(mo_name)
        if mo:
            return f"{year:04d}-{mo:02d}-{day:02d}"
    m = re.search(r"Data:\s*(\d{2})/(\d{2})/(\d{4})", text or "", re.I)
    if m:
        d, mo, y = m.groups()
        return f"{y}-{mo}-{d}"
    return None


def _extract_judges(text: str) -> list[str]:
    m = re.search(
        r"Ju[ií]zes?:\s*(.+?)\s*(?:Figurantes?:|Inscri[cç][õo]es|Valores|Prazo|Local:|$)",
        text or "",
        re.I | re.S,
    )
    if not m:
        return []
    raw = m.group(1).strip(" .;")
    parts = re.split(r"[\n,;]+", raw)
    return [re.sub(r"\s+", " ", p).strip(" .;-") for p in parts if p.strip(" .;-")]


def _extract_title(lines: list[str], fallback: str) -> str:
    # La línea real del título suele aparecer justo después del último "Testes" del menú
    start_idx = 0
    for i, line in enumerate(lines):
        if line.strip().lower() == "testes":
            start_idx = i + 1
    for line in lines[start_idx : start_idx + 5]:
        cleaned = re.sub(r"\s*-\s*Evento\s+[ÚU]nico\s*$", "", line, flags=re.I).strip()
        if not cleaned or len(cleaned) < 5:
            continue
        if re.match(r"^\d{2}/[A-ZÇ]+", cleaned.upper()):
            continue
        return cleaned
    return fallback


def _extract_location(lines: list[str]) -> str:
    for i, line in enumerate(lines):
        if line.strip().lower() in ("localização", "localizacao", "local"):
            if i + 1 < len(lines):
                loc = lines[i + 1].strip()
                if loc and not loc.startswith("©"):
                    return loc
    return "Brasil"


def discover_cbkc_events(min_year: int = MIN_YEAR) -> list[dict[str, Any]]:
    r = requests.get(LIST_URL, headers=HEADERS, timeout=25)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    seen: set[str] = set()
    found: list[dict[str, Any]] = []
    for a in soup.find_all("a", href=re.compile(r"detalhe-competicao\.php\?id=(\d+)")):
        href = a["href"]
        m_id = re.search(r"id=(\d+)", href)
        if not m_id:
            continue
        cbkc_id = m_id.group(1)
        if cbkc_id in seen:
            continue
        parent_txt = re.sub(r"\s+", " ", a.parent.get_text(" ", strip=True)) if a.parent else ""
        list_date = _parse_list_date(parent_txt)
        if not list_date or int(list_date[:4]) < min_year:
            continue
        seen.add(cbkc_id)
        found.append({
            "cbkc_id": cbkc_id,
            "list_date": list_date,
            "url": f"{BASE_URL}detalhe-competicao.php?id={cbkc_id}",
        })
    return found


def fetch_cbkc_event_detail(item: dict[str, Any]) -> dict[str, Any]:
    url = item["url"]
    cbkc_id = item["cbkc_id"]
    r = requests.get(url, headers=HEADERS, timeout=25)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    lines = [s.strip() for s in soup.stripped_strings if s.strip()]
    full_text = "\n".join(lines)

    title = _extract_title(lines, f"CBKC IGP #{cbkc_id}")
    iso_date = _parse_detail_date(full_text) or item["list_date"]
    location = _extract_location(lines)
    judges = _extract_judges(full_text)

    ev: dict[str, Any] = {
        "id": f"cbkc-igp-{cbkc_id}",
        "league": "CBKC",
        "date": iso_date,
        "title": {"es": title, "en": title, "pt": title},
        "location": {"es": location, "en": location, "pt": location},
        "source": "CBKC",
        "link": url,
    }
    if judges:
        ev["judges"] = judges
    return ev


def upsert_cbkc_events(events: list[dict], new_events: list[dict]) -> bool:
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


def update_cbkc_events(events: list[dict]) -> bool:
    try:
        items = discover_cbkc_events(MIN_YEAR)
    except Exception as exc:
        print(f"[ERR CBKC DISCOVER] {exc}")
        return False

    print(f"[CBKC] {len(items)} eventos descubiertos (>= {MIN_YEAR})")
    new_events: list[dict[str, Any]] = []
    for item in items:
        try:
            new_events.append(fetch_cbkc_event_detail(item))
        except Exception as exc:
            print(f"[ERR CBKC {item['cbkc_id']}] {exc}")

    return upsert_cbkc_events(events, new_events)
