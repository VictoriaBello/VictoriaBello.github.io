import json
import re
from pathlib import Path
from typing import Any
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://cnacbkc.com.br/app/views/"
LIST_URL = f"{BASE_URL}igp.php"
OUT_PATH = Path("data/results_cbkc.json")
HEADERS = {"User-Agent": "Mozilla/5.0"}
MIN_YEAR = 2025


def _to_int(val: str) -> int | None:
    m = re.search(r"\d+", val or "")
    return int(m.group(0)) if m else None


def _parse_date(text: str) -> str | None:
    m = re.search(r"(\d{2})-(\d{2})-(\d{4})", text or "")
    if not m:
        return None
    d, mo, y = m.groups()
    return f"{y}-{mo}-{d}"


def discover_events(min_year: int = MIN_YEAR) -> list[dict[str, Any]]:
    r = requests.get(LIST_URL, headers=HEADERS, timeout=25)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    seen: set[str] = set()
    events: list[dict[str, Any]] = []
    for a in soup.find_all("a", href=re.compile(r"detalhe-competicao\.php\?id=(\d+)")):
        href = a["href"]
        m_id = re.search(r"id=(\d+)", href)
        if not m_id:
            continue
        ev_id = m_id.group(1)
        if ev_id in seen:
            continue
        parent_txt = re.sub(r"\s+", " ", a.parent.get_text(" ", strip=True)) if a.parent else ""
        iso_date = _parse_date(parent_txt)
        if not iso_date:
            continue
        year = int(iso_date[:4])
        if year < min_year:
            continue
        seen.add(ev_id)
        events.append({
            "cbkc_id": ev_id,
            "date": iso_date,
            "year": year,
            "url": f"{BASE_URL}detalhe-competicao.php?id={ev_id}",
        })
    return events


def parse_event_results(url: str, cbkc_id: str, iso_date: str, year: int) -> dict[str, Any] | None:
    r = requests.get(url, headers=HEADERS, timeout=25)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    title_el = soup.find(["h1", "h2", "h3"])
    raw_title = title_el.get_text(" ", strip=True) if title_el else f"CBKC IGP {cbkc_id}"
    raw_title = re.sub(r"\s+", " ", raw_title)

    podium: list[dict[str, Any]] = []
    for table in soup.find_all("table"):
        prev = table.find_previous(["h1", "h2", "h3", "h4", "h5", "div", "p"])
        heading = prev.get_text(" ", strip=True).upper() if prev else ""
        if "IGP3" not in heading:
            continue
        rows = table.find_all("tr")
        for tr in rows[1:]:
            cols = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
            if len(cols) < 11:
                continue
            place = _to_int(cols[0])
            handler = cols[2] or cols[1]
            dog = cols[4]
            a = _to_int(cols[6])
            b = _to_int(cols[7])
            c = _to_int(cols[8])
            total = _to_int(cols[9])
            status = cols[10].upper() if len(cols) > 10 else ""
            if place is None or not handler or not dog or total is None:
                continue
            podium.append({
                "place": place,
                "handler": handler,
                "country": "BR",
                "dog": dog,
                "a": a,
                "b": b,
                "c": c,
                "total": total,
                "rating": status,
            })
        if podium:
            break

    if not podium:
        return None

    return {
        "id": f"cbkc-igp-{cbkc_id}",
        "league": "CBKC",
        "year": year,
        "date": iso_date,
        "location": {"es": "Brasil", "en": "Brazil"},
        "title": {"es": raw_title, "en": raw_title},
        "source": "CBKC",
        "link": url,
        "podium": sorted(podium, key=lambda x: x["place"]),
    }


def merge_into_results(new_items: list[dict[str, Any]], out_path: Path = OUT_PATH) -> None:
    existing: list[dict[str, Any]] = []
    if out_path.exists():
        existing = json.loads(out_path.read_text(encoding="utf-8"))
    by_id = {item["id"]: item for item in existing if item.get("id")}
    for item in new_items:
        by_id[item["id"]] = item
    merged = sorted(by_id.values(), key=lambda x: (x.get("date", ""), x.get("id", "")), reverse=True)
    out_path.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    events = discover_events(MIN_YEAR)
    print(f"[CBKC] {len(events)} eventos encontrados (>= {MIN_YEAR})")
    results: list[dict[str, Any]] = []
    for ev in events:
        try:
            rec = parse_event_results(ev["url"], ev["cbkc_id"], ev["date"], ev["year"])
            if rec:
                results.append(rec)
        except Exception as exc:
            print(f"[ERR CBKC {ev['cbkc_id']}] {exc}")
    if results:
        merge_into_results(results)
        print(f"[CBKC] {len(results)} resultados IGP3 guardados en {OUT_PATH}")
    else:
        print("[CBKC] Sin resultados IGP3 para guardar.")


if __name__ == "__main__":
    main()
