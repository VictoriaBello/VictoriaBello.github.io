from scripts.common.events import upsert_event_record
import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List

import subprocess
from bs4 import BeautifulSoup

URL = "https://amigosdelrottweiler.com/eventos.html"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}

MONTHS = {
    "enero": "01",
    "febrero": "02",
    "marzo": "03",
    "abril": "04",
    "mayo": "05",
    "junio": "06",
    "julio": "07",
    "agosto": "08",
    "septiembre": "09",
    "octubre": "10",
    "noviembre": "11",
    "diciembre": "12",
}


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")[:70]


def parse_acrr_events(soup: BeautifulSoup) -> List[Dict[str, Any]]:
    events: List[Dict[str, Any]] = []
    # Busca bloques con fechas DD/MM/YYYY en el cronograma ACRR
    text_blocks = soup.find_all(["article", "div", "li"])
    seen = set()

    for block in text_blocks:
        txt = block.get_text(" ", strip=True)
        m = re.search(r"(\d{2})/(\d{2})/(20\d{2})", txt)
        if not m or len(txt) > 350 or "Exp." not in txt:
            continue

        day, month, year = m.groups()
        iso_date = f"{year}-{month}-{day}"
        title = txt.split("·")[0].strip() if "Destacada" in txt else txt[:120].strip()
        if "Nacional de Cría" in txt:
            title = f"Nacional de Cría ACRR {year}"
        elif "Primera Copa Sudamericana" in txt:
            title = f"Primera Copa Sudamericana del Rottweiler {year}"
        else:
            exp_m = re.findall(r"Exp\.\s*N[º°]\s*\d+", txt)
            exp_str = " / ".join(exp_m) if exp_m else "Exposición ACRR"
            title = f"ACRR {exp_str}"

        loc = "Buenos Aires, Argentina"
        if "Monte Grande" in txt:
            loc = "Predio POA Monte Grande, Buenos Aires, Argentina"
        elif "Las Clavelinas" in txt:
            loc = "Predio Las Clavelinas, Buenos Aires, Argentina"

        ev_id = f"acrr-{slugify(title)}-{iso_date}"
        if ev_id in seen:
            continue
        seen.add(ev_id)

        events.append({
            "id": ev_id,
            "league": "ACRR",
            "country": "AR",
            "type": "national",
            "color": "#F5D0A9",
            "startDate": iso_date,
            "endDate": iso_date,
            "location": {"es": loc, "en": loc},
            "title": {"es": title, "en": title},
            "source": "Amigos del Rottweiler (ACRR)",
            "link": URL + "#cronograma",
        })

    return events


def parse_international_events(soup: BeautifulSoup) -> List[Dict[str, Any]]:
    events: List[Dict[str, Any]] = []
    seen = set()

    for card in soup.find_all("article", class_="doctrine-card"):
        kicker_el = card.find("span", class_="editorial-kicker")
        heading_el = card.find("h3")
        if not kicker_el or not heading_el:
            continue

        kicker = kicker_el.get_text(" ", strip=True)
        title = heading_el.get_text(" ", strip=True)
        if "a confirmar" in kicker.lower() or "a anunciar" in title.lower():
            continue

        m_range = re.search(
            r"(\d{1,2})\s*[–\-]\s*(\d{1,2})\s+(?:de\s+)?(enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)\s+(20\d{2})",
            kicker,
            re.I,
        )
        m_single = re.search(
            r"(\d{1,2})\s+(?:de\s+)?(enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)\s+(20\d{2})",
            kicker,
            re.I,
        )

        if m_range:
            d1, d2, mon, year = m_range.groups()
            mm = MONTHS[mon.lower()]
            start_date = f"{year}-{mm}-{int(d1):02d}"
            end_date = f"{year}-{mm}-{int(d2):02d}"
        elif m_single:
            d1, mon, year = m_single.groups()
            mm = MONTHS[mon.lower()]
            start_date = f"{year}-{mm}-{int(d1):02d}"
            end_date = start_date
        else:
            continue

        # Extraer ubicación si viene después del último "·" en el kicker
        parts = [pt.strip() for pt in kicker.split("·") if pt.strip()]
        loc = parts[-1] if len(parts) >= 2 and not re.search(r"20\d{2}", parts[-1]) else "Ver fuente oficial"

        link_el = card.find("a", href=True)
        link = link_el["href"] if link_el else URL

        if any(k in title for k in ("ADRK", "Klubsieger", "Körung", "ZTP")):
            league, country = "ADRK", "DE"
        elif "IFR" in title:
            league, country = "IFR", "INT"
        else:
            league, country = "FCI", "INT"

        ev_id = f"{league.lower()}-{slugify(title)}-{start_date}"
        if ev_id in seen:
            continue
        seen.add(ev_id)

        events.append({
            "id": ev_id,
            "league": league,
            "country": country,
            "type": "international",
            "color": "#D7BDE2",
            "startDate": start_date,
            "endDate": end_date,
            "location": {"es": loc, "en": loc},
            "title": {"es": title, "en": title},
            "source": f"Amigos del Rottweiler ({league})",
            "link": link,
        })

    return events



IFR_URL = "https://www.ifrrottweilers.org/news/future-events/"

EN_MONTHS = {
    "january": "01", "february": "02", "march": "03", "april": "04",
    "may": "05", "june": "06", "july": "07", "august": "08",
    "september": "09", "october": "10", "november": "11", "december": "12",
}


def parse_ifr_official_events() -> List[Dict[str, Any]]:
    html = subprocess.check_output(
        ["curl", "-sL", "--max-time", "20", IFR_URL],
        text=True,
        encoding="utf-8",
    )
    soup = BeautifulSoup(html, "html.parser")
    events: List[Dict[str, Any]] = []

    for tr in soup.find_all("tr"):
        cols = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if len(cols) < 4:
            continue
        year, title, location, dates = cols[0], cols[1], re.sub(r"\s+", " ", cols[2]), cols[3]
        if not re.fullmatch(r"20\d{2}", year) or "upcoming" in dates.lower():
            continue

        m = re.search(r"(\d{1,2})\s*[–\-]\s*(\d{1,2})\s+([A-Za-z]+)", dates)
        if not m:
            continue
        d1, d2, mon = m.groups()
        mm = EN_MONTHS.get(mon.lower())
        if not mm:
            continue

        start_date = f"{year}-{mm}-{int(d1):02d}"
        end_date = f"{year}-{mm}-{int(d2):02d}"
        ev_id = f"ifr-{slugify(title)}-{start_date}"

        events.append({
            "id": ev_id,
            "league": "IFR",
            "country": "INT",
            "type": "international",
            "color": "#D7BDE2",
            "startDate": start_date,
            "endDate": end_date,
            "location": {"es": location, "en": location},
            "title": {"es": title, "en": title},
            "source": "IFR Official (ifrrottweilers.org)",
            "link": IFR_URL,
        })

    return events

def merge_events(existing_path: Path, new_events: List[Dict[str, Any]]) -> int:
    existing: List[Dict[str, Any]] = []
    if existing_path.exists():
        existing = json.loads(existing_path.read_text(encoding="utf-8"))

    by_id = {ev["id"]: ev for ev in existing if "id" in ev}
    added = 0
    def _dedup_key(e: Dict[str, Any]):
        return (e.get("league"), e.get("startDate"), e.get("endDate"))

    def _is_official_ifr(e: Dict[str, Any]) -> bool:
        return "ifrrottweilers.org" in str(e.get("source", "")).lower()

    by_key: Dict[Any, Dict[str, Any]] = {}
    for ev in by_id.values():
        k = _dedup_key(ev)
        if k not in by_key or (_is_official_ifr(ev) and not _is_official_ifr(by_key[k])):
            by_key[k] = ev

    for ev in new_events:
        k = _dedup_key(ev)
        if k not in by_key:
            by_key[k] = ev
            added += 1
        elif _is_official_ifr(ev) and not _is_official_ifr(by_key[k]):
            merged_ev, _ = upsert_event_record(by_key[k], ev)
            by_key[k] = merged_ev
        elif _is_official_ifr(ev) == _is_official_ifr(by_key[k]):
            merged_ev, _ = upsert_event_record(by_key[k], ev)
            by_key[k] = merged_ev

    by_id = {ev["id"]: ev for ev in by_key.values()}

    merged = sorted(by_id.values(), key=lambda x: x.get("startDate", ""))
    existing_path.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return added


def main():
    parser = argparse.ArgumentParser(description="Fetch ACRR/ADRK/IFR events from amigosdelrottweiler.com")
    parser.add_argument("--out", default="data/events.json")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    html = subprocess.check_output(
        ["curl", "-sL", "--max-time", "20", URL],
        text=True,
        encoding="utf-8",
    )
    soup = BeautifulSoup(html, "html.parser")

    acrr = parse_acrr_events(soup)
    intl = parse_international_events(soup)
    ifr_official = parse_ifr_official_events()
    all_events = acrr + intl + ifr_official

    print(f"ACRR: {len(acrr)} | Intl (ADRK/IFR/FCI): {len(intl)} | IFR Official: {len(ifr_official)} | Total: {len(all_events)}")
    if args.dry_run:
        for ev in all_events:
            print(f"  [{ev['league']}] {ev['startDate']} -> {ev['title']['es']}")
    elif all_events:
        added = merge_events(Path(args.out), all_events)
        print(f"Nuevos agregados a {args.out}: {added}")


if __name__ == "__main__":
    main()
