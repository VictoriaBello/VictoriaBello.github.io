import re
from typing import Any
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from scripts.common.events import HEADERS, parse_generic_judges, upsert_event_record

BASE_URL = "https://clubepastoralemao.com.br"
CALENDAR_URL = f"{BASE_URL}/calendario"
TIMEOUT = 45

PT_MONTHS = {
    "janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3,
    "abril": 4, "maio": 5, "junho": 6, "julho": 7,
    "agosto": 8, "setembro": 9, "outubro": 10,
    "novembro": 11, "dezembro": 12,
}

WORK_KEYWORDS = ("igp", "bh", "prova de trabalho", "adestramento", "detecção", "deteccao", "rastreamento")
EXCLUDE_KEYWORDS = ("exposição", "exposicao", "estrutura e criação", "estrutura e criacao")


def _is_working_trial(text: str) -> bool:
    low = (text or "").lower()
    if any(k in low for k in EXCLUDE_KEYWORDS):
        return False
    return any(k in low for k in WORK_KEYWORDS)


def _parse_pt_date(text: str) -> str | None:
    m = re.search(
        r"(\d{1,2})\s+de\s+([a-zç]+)\s+de\s+(\d{4})",
        text or "",
        re.I,
    )
    if m:
        day, mo_name, year = int(m.group(1)), m.group(2).lower(), int(m.group(3))
        mo = PT_MONTHS.get(mo_name)
        if mo:
            return f"{year:04d}-{mo:02d}-{day:02d}"
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", text or "")
    if m:
        return m.group(0)
    m = re.search(r"(\d{2})/(\d{2})/(\d{4})", text or "")
    if m:
        d, mo, y = m.groups()
        return f"{y}-{mo}-{d}"
    return None


BR_STATES = r"(?:AC|AL|AP|AM|BA|CE|DF|ES|GO|MA|MT|MS|MG|PA|PB|PR|PE|PI|RJ|RN|RS|RO|RR|SC|SP|SE|TO)"

def _extract_location(text: str) -> str:
    matches = re.findall(rf"([A-Za-zÀ-ÿ]+(?:\s+[A-Za-zÀ-ÿ]+)*\s*-\s*{BR_STATES})\b", text or "")
    if not matches:
        return "Brasil"
    city = matches[-1].strip(" -.,")
    city = re.sub(r"^.*\b(?:IGP|BH|DT|TI|Adestramento|Trabalho|Detec[cç][aã]o)\b\s*", "", city, flags=re.I)
    return city.strip(" -–.,") or "Brasil"


def _extract_category(text: str) -> str:
    low = (text or "").lower()
    cats = []
    if "igp" in low:
        cats.append("IGP")
    if re.search(r"\bbh\b", low):
        cats.append("BH")
    if "detec" in low:
        cats.append("Detecção")
    return " / ".join(cats) if cats else "IGP"


def _fetch_detail(url: str) -> dict[str, Any]:
    r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    for tag in soup.find_all(["nav", "header", "footer", "script", "style"]):
        tag.decompose()
    text = " ".join(soup.get_text(" ", strip=True).split())
    return {"text": text, "judges": parse_generic_judges(text)}


def parse_cbpa_calendar(html: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    seen: set[str] = set()
    items: list[dict[str, Any]] = []

    for a in soup.find_all("a", href=True):
        href = urljoin(BASE_URL, a["href"])
        m = re.search(r"/calendario/detalhes/(\d+)", href)
        if not m:
            continue
        ev_id = m.group(1)
        if ev_id in seen:
            continue
        label = " ".join(a.get_text(" ", strip=True).split()).lstrip("> ").strip()
        if not _is_working_trial(label):
            continue
        seen.add(ev_id)
        items.append({
            "ev_id": ev_id,
            "label": label,
            "link": href,
            "startDate": _parse_pt_date(label),
            "city": _extract_location(label),
            "category": _extract_category(label),
        })
    return items


def update_cbpa_events(events: list[dict[str, Any]]) -> bool:
    try:
        r = requests.get(CALENDAR_URL, headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
    except Exception as exc:
        print(f"[ERR CBPA CALENDAR] {exc}")
        return False

    candidates = parse_cbpa_calendar(r.text)
    index_by_id = {ev.get("id"): i for i, ev in enumerate(events) if ev.get("id")}
    changed_any = False

    for c in candidates:
        detail_text = ""
        judges = None
        try:
            detail = _fetch_detail(c["link"])
            detail_text = detail["text"]
            judges = detail["judges"]
        except Exception as exc:
            print(f"[WARN CBPA DETAIL {c['ev_id']}] {exc}")

        start_date = c["startDate"] or _parse_pt_date(detail_text)
        if not start_date:
            continue

        title_clean = re.sub(r"\s+\d{1,2}\s+de\s+[a-zç]+\s+de\s+\d{4}.*$", "", c["label"], flags=re.I).strip()
        rec_id = f"cbpa-{c['ev_id']}"
        incoming: dict[str, Any] = {
            "id": rec_id,
            "title": {
                "es": title_clean,
                "en": title_clean,
                "pt": title_clean,
            },
            "league": "CBPA",
            "country": "BR",
            "city": c["city"],
            "startDate": start_date,
            "category": c["category"],
            "source": "CBPA",
            "link": c["link"],
        }
        if judges:
            incoming["judges"] = judges

        if rec_id in index_by_id:
            idx = index_by_id[rec_id]
            merged, ch = upsert_event_record(events[idx], incoming)
            if ch:
                events[idx] = merged
                changed_any = True
        else:
            events.append(incoming)
            index_by_id[rec_id] = len(events) - 1
            changed_any = True

    print(f"[CBPA EVENTS] {len(candidates)} pruebas detectadas | changed={changed_any}")
    return changed_any
