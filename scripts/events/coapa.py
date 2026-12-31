import html
import re
from typing import Any

import requests
from bs4 import BeautifulSoup

from scripts.common.events import HEADERS, upsert_event_record

API_URL = "https://coapa.org/wp-json/wp/v2/posts?per_page=30"
MIN_YEAR = 2025

ES_MONTHS = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4,
    "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "setiembre": 9, "octubre": 10,
    "noviembre": 11, "diciembre": 12,
}

SKIP_KEYWORDS = (
    "resultado", "estatuto", "reglamento", "reglamentario",
    "boletín", "boletin", "reporte", "agradecimiento",
    "directorio", "todos los caminos", "sieger's de miembros",
    "sieger’s de miembros", "siegers de miembros",
)

COUNTRIES = (
    ("chile", {"es": "Chile", "en": "Chile"}),
    ("perú", {"es": "Perú", "en": "Peru"}),
    ("peru", {"es": "Perú", "en": "Peru"}),
    ("brasil", {"es": "Brasil", "en": "Brazil"}),
    ("brazil", {"es": "Brasil", "en": "Brazil"}),
    ("argentina", {"es": "Argentina", "en": "Argentina"}),
    ("uruguay", {"es": "Uruguay", "en": "Uruguay"}),
    ("colombia", {"es": "Colombia", "en": "Colombia"}),
    ("ecuador", {"es": "Ecuador", "en": "Ecuador"}),
    ("méxico", {"es": "México", "en": "Mexico"}),
    ("mexico", {"es": "México", "en": "Mexico"}),
)


def _clean_text(raw: str) -> str:
    txt = BeautifulSoup(raw or "", "html.parser").get_text(" ", strip=True)
    return re.sub(r"\s+", " ", html.unescape(txt)).strip()


def _parse_event_date(text: str) -> str | None:
    # "27 y 28 de Octubre 2027" / "del 29 al 31 de Octubre 2027" / "15 de Mayo de 2026"
    m = re.search(
        r"(?:del\s+)?(\d{1,2})(?:\s*(?:y|al|a|-)\s*\d{1,2})?\s*de\s*([a-záéíóú]+)(?:\s+de)?\s+(\d{4})",
        text or "",
        re.I,
    )
    if not m:
        return None
    day, mo_name, year = int(m.group(1)), m.group(2).lower(), int(m.group(3))
    mo = ES_MONTHS.get(mo_name)
    if not mo:
        return None
    return f"{year:04d}-{mo:02d}-{day:02d}"


def _infer_location(text: str) -> dict[str, str]:
    low = (text or "").lower()
    for key, loc in COUNTRIES:
        if key in low:
            return dict(loc)
    return {"es": "América (COAPA)", "en": "Americas (COAPA)"}


def _is_event_post(title: str, body: str) -> bool:
    low_title = title.lower()
    if any(k in low_title for k in SKIP_KEYWORDS):
        return False
    combined = f"{title} {body}".lower()
    return any(k in combined for k in ("coapa", "campeonato", "crianza", "igp", "panamericano"))


def discover_coapa_events(min_year: int = MIN_YEAR) -> list[dict[str, Any]]:
    r = requests.get(API_URL, headers=HEADERS, timeout=25)
    r.raise_for_status()
    posts = r.json()
    found: list[dict[str, Any]] = []
    for p in posts:
        post_id = p.get("id")
        link = p.get("link")
        title = _clean_text(p.get("title", {}).get("rendered", ""))
        body = _clean_text(p.get("content", {}).get("rendered", ""))
        if not post_id or not link or not title:
            continue
        if not _is_event_post(title, body):
            continue

        iso_date = _parse_event_date(f"{title} {body}")
        if not iso_date:
            # Si no hay fecha explícita en texto, usar año del título si existe o fecha del post
            m_year = re.search(r"\b(20\d{2})\b", title)
            pub_date = (p.get("date") or "")[:10]
            iso_date = pub_date if pub_date else (f"{m_year.group(1)}-01-01" if m_year else "")
        if not iso_date or int(iso_date[:4]) < min_year:
            continue

        found.append({
            "id": f"coapa-wp-{post_id}",
            "league": "COAPA",
            "date": iso_date,
            "title": {"es": title, "en": title},
            "location": _infer_location(f"{title} {body}"),
            "source": "COAPA",
            "link": link,
        })
    return found


def upsert_coapa_events(events: list[dict], new_events: list[dict]) -> bool:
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


def update_coapa_events(events: list[dict]) -> bool:
    try:
        new_events = discover_coapa_events(MIN_YEAR)
    except Exception as exc:
        print(f"[ERR COAPA DISCOVER] {exc}")
        return False

    print(f"[COAPA] {len(new_events)} eventos descubiertos (>= {MIN_YEAR})")
    return upsert_coapa_events(events, new_events)
