import argparse
import json
import re
from pathlib import Path

import requests
from bs4 import BeautifulSoup

RESULTS_PATH = Path("data/results_fmbb.json")

FMBB_EVENTS = [
    {
        "id": "fmbb-2026",
        "url": "https://www.fmbb.be/assets/documents/2026/IGP_Results_Finale_Public.html",
        "league": "FMBB",
        "year": 2026,
        "date": "2026-05-11 / 2026-05-16",
        "location": {"es": "Pecica, Rumania", "en": "Pecica, Romania"},
        "title": {"es": "FMBB World Championship 2026 (IGP3)", "en": "FMBB World Championship 2026 (IGP3)"},
        "source": "FMBB",
        "scope": "international",
        "category": "IGP 3",
    },
]

HEADERS = {"User-Agent": "Mozilla/5.0"}


def parse_score(text: str) -> int | float | None:
    cleaned = text.strip().replace(",", ".")
    if not cleaned:
        return None
    try:
        val = float(cleaned)
        return int(val) if val.is_integer() else val
    except ValueError:
        return None


def igp_rating(total: int | float | None) -> str:
    if total is None:
        return ""
    if total >= 286:
        return "V"
    if total >= 270:
        return "SG"
    if total >= 240:
        return "G"
    if total >= 210:
        return "B"
    return "M"


def parse_fmbb_finale(html_content: str) -> list[dict]:
    soup = BeautifulSoup(html_content, "html.parser")
    rows: list[dict] = []

    for group in soup.select("tbody.data-row-group"):
        tr = group.select_one("tr.data-row")
        if not tr:
            continue
        tds = tr.find_all("td")
        if len(tds) < 10:
            continue

        catalog = tds[0].get_text(" ", strip=True)
        country_m = re.match(r"^([A-Z]{2,3})-", catalog)
        country = country_m.group(1) if country_m else ""

        handler = tds[4].get_text(" ", strip=True)
        dog = tds[5].get_text(" ", strip=True)
        a = parse_score(tds[6].get_text(" ", strip=True))
        b = parse_score(tds[7].get_text(" ", strip=True))
        c = parse_score(tds[8].get_text(" ", strip=True))
        total = parse_score(tds[9].get_text(" ", strip=True))

        if not handler or total is None:
            continue

        rows.append({
            "handler": handler,
            "country": country,
            "dog": dog,
            "breed": "Malinois",
            "a": a,
            "b": b,
            "c": c,
            "total": total,
            "rating": igp_rating(total),
        })

    rows.sort(key=lambda x: (x["total"] is None, -(x["total"] or 0)))
    for idx, r in enumerate(rows, start=1):
        r["place"] = idx
    return [
        {
            "place": r["place"],
            "handler": r["handler"],
            "country": r["country"],
            "dog": r["dog"],
            "breed": r["breed"],
            "a": r["a"],
            "b": r["b"],
            "c": r["c"],
            "total": r["total"],
            "rating": r["rating"],
        }
        for r in rows
    ]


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
    print(f"FMBB: {len(new_items)} eventos actualizados | Total en {RESULTS_PATH}: {len(combined)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Scraper de resultados FMBB desde fmbb.be.")
    parser.add_argument("--dry-run", action="store_true", help="Ejecuta el scraper sin modificar data/results_fmbb.json")
    args = parser.parse_args()

    session = requests.Session()
    session.headers.update(HEADERS)
    collected: list[dict] = []

    for ev in FMBB_EVENTS:
        resp = session.get(ev["url"], timeout=20)
        resp.raise_for_status()
        resp.encoding = "utf-8"
        podium = parse_fmbb_finale(resp.text)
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
