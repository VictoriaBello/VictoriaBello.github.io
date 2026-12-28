import re
from datetime import date

from scripts.common.events import clean_judges, fetch_text, merge_judges


def parse_wusv_judges(text: str) -> dict | None:
    patterns = {
        "head": r"Oberrichter(?:/\s*Head Judge)?:?\s*(NN|[^/]+?\([A-Za-z]+\))",
        "tracking": r"Fährten(?:aufsicht|beauftragter)(?:/\s*Tracking Commissioner)?:?\s*(NN|[^/]+?\([A-Za-z]+\))",
        "a": r"Abteilung(?:/\s*Section)?\s*A(?:\s*/\s*Section A)?:?\s*(NN|[^/]+?\([A-Za-z]+\))",
        "b": r"Abteilung(?:/\s*Section)?\s*B(?:\s*/\s*Section B)?:?\s*(NN|[^/]+?\([A-Za-z]+\))",
        "c": r"Abteilung(?:/\s*Section)?\s*C(?:\s*/\s*Section C)?:?\s*(NN|[^/]+?\([A-Za-z]+\))",
    }
    judges = {}
    for key, pat in patterns.items():
        m = re.search(pat, text)
        if m:
            judges[key] = m.group(1).strip()
    return clean_judges(judges)


def update_wusv_judges(events: list[dict]) -> bool:
    today = date.today().isoformat()
    changed = False
    for ev in events:
        if ev.get("endDate", "") < today or not ev.get("link"):
            continue
        if ev.get("league") == "WUSV" and "wusv.org" in ev["link"]:
            try:
                text = fetch_text(ev["link"])
                if merge_judges(ev, parse_wusv_judges(text)):
                    changed = True
                    print(f"[WUSV JUDGES UPDATED] {ev['id']}")
            except Exception as exc:
                print(f"[ERR WUSV] {ev['id']}: {exc}")
    return changed


def upsert_wusv_events(events: list[dict], new_events: list[dict]) -> bool:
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
