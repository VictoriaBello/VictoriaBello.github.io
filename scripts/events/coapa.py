from scripts.common.events import fetch_text

COAPA_URL = "https://coapa.org/"


def update_coapa_events(events: list[dict]) -> bool:
    try:
        text = fetch_text(COAPA_URL)
        print(f"[COAPA CHECK] HTTP 200 | {len(text)} chars en home.")
    except Exception as exc:
        print(f"[ERR COAPA] {exc}")
    return False


def upsert_coapa_events(events: list[dict], new_events: list[dict]) -> bool:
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
