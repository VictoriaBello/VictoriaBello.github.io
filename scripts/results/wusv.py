import argparse
import json
import re
from pathlib import Path

import requests
from bs4 import BeautifulSoup

RESULTS_PATH = Path("data/results_wusv.json")

WUSV_EVENTS = [
    {
        "id": "wusv-2026",
        "url": "https://www.venoom.com/pages/results-wusv-world-championship-2026",
        "league": "WUSV",
        "year": 2026,
        "date": "2026-10-07 / 2026-10-11",
        "location": {
            "es": "Nova Gorica / Vipolže, Eslovenia",
            "en": "Nova Gorica / Vipolže, Slovenia",
        },
        "title": {
            "es": "WUSV World Championship IP 2026",
            "en": "WUSV World Championship IP 2026",
        },
        "source": "WUSV",
        "scope": "international",
        "category": "IGP 3",
    },
]


def extract_int(value: str) -> int | None:
    m = re.search(r"-?\d+", value or "")
    return int(m.group(0)) if m else None


def extract_country_code(code: str) -> str:
    m = re.match(r"^([A-Z]{2,3})-", (code or "").strip().upper())
    return m.group(1) if m else (code or "").strip()


def fetch_html(session: requests.Session, url: str) -> str | None:
    resp = session.get(
        url,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=30,
    )
    if resp.status_code != 200:
        return None
    resp.encoding = resp.apparent_encoding or "utf-8"
    return resp.text


def parse_wusv_podium(html_content: str) -> list[dict]:
    soup = BeautifulSoup(html_content, "html.parser")
    podium: list[dict] = []

    for tr in soup.select("tbody tr"):
        tds = tr.find_all("td")
        if len(tds) < 10:
            continue

        parts = [td.get_text(" ", strip=True) for td in tds]
        place = extract_int(parts[0])
        if place is None:
            continue

        podium.append({
            "place": place,
            "handler": parts[2],
            "country": extract_country_code(parts[1]),
            "dog": parts[3],
            "breed": "Pastor Alemán",
            "a": extract_int(parts[5]),
            "b": extract_int(parts[6]),
            "c": extract_int(parts[7]),
            "total": extract_int(parts[8]),
            "rating": parts[9],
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
    print(f"WUSV: {len(new_items)} eventos actualizados | Total en {RESULTS_PATH}: {len(combined)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Scraper de resultados WUSV desde VENOOM.")
    parser.add_argument("--dry-run", action="store_true", help="Ejecuta el scraper sin modificar data/results_wusv.json")
    args = parser.parse_args()

    session = requests.Session()
    collected: list[dict] = []

    for ev in WUSV_EVENTS:
        html = fetch_html(session, ev["url"])
        if not html:
            print(f"[WARN] Sin respuesta para {ev['id']}")
            continue

        podium = parse_wusv_podium(html)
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
