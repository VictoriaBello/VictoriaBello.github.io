import argparse
import json
import sys
from pathlib import Path

import requests
from bs4 import BeautifulSoup

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import fetch_caniva_results as caniva

RESULTS_PATH = Path("data/results_rsv2000.json")

RSV_EVENTS = [
    {
        "id": "rsv2000-2026",
        "url": "https://rsv2000.caniva.com/event/22018/01--04-10-2026-I-RSV-WM-f%C3%BCr-Deutsche---und-Belgische-Sch%C3%A4ferhunde/resultAll",
        "league": "RSV2000",
        "year": 2026,
        "date": "2026-10-01 / 2026-10-04",
        "location": {"es": "Straßberg, Alemania", "en": "Straßberg, Germany"},
        "title": {"es": "RSV2000 World Championship 2026", "en": "RSV2000 World Championship 2026"},
        "source": "RSV2000",
        "scope": "international",
        "category": "IGP 3",
    },
]

SCHH_TARGET_CLASSES = {
    "schh_1": "IGP 1",
    "schh_2": "IGP 2",
    "schh_3": "IGP 3",
    **caniva.TARGET_CLASSES,
}


def parse_rsv_podium(html_content: str, source_url: str) -> list[dict]:
    import re
    soup = BeautifulSoup(html_content, "html.parser")
    podium = []
    for tr in soup.select("tbody tr.item"):
        tds = tr.find_all("td")
        if len(tds) < 12:
            continue
        parts = [td.get_text(" ", strip=True) for td in tds]
        place = caniva.extract_int(parts[0])
        if place is None:
            continue
        handler_raw = parts[3]
        country_m = re.search(r"\(([A-Z]{2,3})\)", handler_raw)
        country = country_m.group(1) if country_m else ""
        handler = re.sub(r"\s*\([A-Z]{2,3}\)\s*", "", handler_raw).strip()
        podium.append({
            "place": place,
            "handler": handler,
            "country": country,
            "dog": parts[5] if len(parts) > 5 else "",
            "breed": parts[6] if len(parts) > 6 else "",
            "a": caniva.extract_int(parts[7]) if len(parts) > 7 else None,
            "b": caniva.extract_int(parts[8]) if len(parts) > 8 else None,
            "c": caniva.extract_int(parts[9]) if len(parts) > 9 else None,
            "total": caniva.extract_int(parts[10]) if len(parts) > 10 else None,
            "rating": parts[11] if len(parts) > 11 else "",
        })
    podium.sort(key=lambda x: (x["place"] is None, x["place"] or 9999))
    return podium


def merge_into_results(new_items: list[dict]) -> None:
    existing = json.loads(RESULTS_PATH.read_text(encoding="utf-8")) if RESULTS_PATH.exists() else []
    by_id: dict[str, dict] = {}
    without_id: list[dict] = []
    for e in existing:
        if e.get("id"):
            by_id[e["id"]] = e
        else:
            without_id.append(e)
    for item in new_items:
        by_id[item["id"]] = item
    combined = list(by_id.values()) + without_id
    RESULTS_PATH.write_text(json.dumps(combined, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"RSV2000: {len(new_items)} eventos actualizados | Total en {RESULTS_PATH}: {len(combined)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Scraper de resultados RSV2000 desde Caniva (schh_3).")
    parser.add_argument("--dry-run", action="store_true", help="Ejecuta el scraper sin modificar data/results_rsv2000.json")
    args = parser.parse_args()

    session = requests.Session()
    collected: list[dict] = []

    for ev in RSV_EVENTS:
        html = caniva.fetch_event_results_html(session, ev["url"])
        if not html:
            print(f"[WARN] Sin respuesta para {ev['id']}")
            continue
        podium = parse_rsv_podium(html, ev["url"])
        if not podium:
            print(f"[WARN] Sin filas parseadas para {ev['id']}")
            continue
        collected.append({
            "id": ev["id"],
            "league": ev["league"],
            "year": ev["year"],
            "date": ev["date"],
            "location": ev["location"],
            "title": ev["title"],
            "source": ev["source"],
            "link": ev["url"],
            "podium": podium[:3],
            "scope": ev["scope"],
            "category": ev["category"],
        })
        print(f"- {ev['id']} | {len(podium)} filas | Top 3: {[p['handler'] for p in podium[:3]]}")

    if args.dry_run:
        print(f"[DRY-RUN] {len(collected)} eventos procesados; no se modificó {RESULTS_PATH}")
    elif collected:
        merge_into_results(collected)


if __name__ == "__main__":
    main()
