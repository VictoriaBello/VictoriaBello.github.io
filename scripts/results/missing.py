import json
from datetime import date
from pathlib import Path
from typing import Any

EVENTS_PATH = Path("data/events.json")
RESULTS_GLOB = "results_*.json"
DATA_DIR = Path("data")


def _load_existing_result_keys() -> tuple[set[str], set[str]]:
    event_ids: set[str] = set()
    urls: set[str] = set()
    for path in sorted(DATA_DIR.glob(RESULTS_GLOB)):
        try:
            rows = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, dict):
                continue
            eid = row.get("eventId") or row.get("event_id")
            if eid:
                event_ids.add(str(eid).strip().lower())
            for key in ("link", "sourceUrl", "url", "resultsUrl"):
                val = row.get(key)
                if val:
                    urls.add(str(val).strip().lower())
    return event_ids, urls


def find_past_events_without_results(
    events: list[dict[str, Any]],
    today: str | None = None,
) -> list[dict[str, Any]]:
    cutoff = today or date.today().isoformat()
    result_ids, result_urls = _load_existing_result_keys()
    missing: list[dict[str, Any]] = []
    for ev in events:
        ev_date = str(ev.get("endDate") or ev.get("date") or "").strip()
        if not ev_date or ev_date >= cutoff:
            continue
        ev_id = str(ev.get("id") or "").strip().lower()
        ev_link = str(ev.get("link") or "").strip().lower()
        if ev_id and ev_id in result_ids:
            continue
        if ev_link and ev_link in result_urls:
            continue
        missing.append({
            "id": ev.get("id"),
            "league": ev.get("league"),
            "date": ev_date,
            "title": ev.get("title", {}).get("es") if isinstance(ev.get("title"), dict) else ev.get("title"),
            "link": ev.get("link"),
        })
    return sorted(missing, key=lambda x: x["date"], reverse=True)


def report_missing_results(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    missing = find_past_events_without_results(events)
    if not missing:
        print("[MISSING RESULTS] 0 eventos pasados sin resultados.")
        return []
    by_league: dict[str, int] = {}
    for item in missing:
        lg = str(item.get("league") or "UNKNOWN")
        by_league[lg] = by_league.get(lg, 0) + 1
    summary = ", ".join(f"{k}={v}" for k, v in sorted(by_league.items()))
    print(f"[MISSING RESULTS] {len(missing)} eventos pasados sin resultados ({summary})")
    for item in missing[:10]:
        print(f"  - [{item['league']}] {item['date']} | {item['id']} | {item['link']}")
    return missing


if __name__ == "__main__":
    evs = json.loads(EVENTS_PATH.read_text(encoding="utf-8"))
    report_missing_results(evs)
