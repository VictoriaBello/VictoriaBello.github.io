from scripts.common.events import fetch_text

COAPA_URL = "https://coapa.org/"


def update_coapa_events(events: list[dict]) -> bool:
    try:
        text = fetch_text(COAPA_URL)
        print(f"[COAPA CHECK] HTTP 200 | {len(text)} chars en home.")
    except Exception as exc:
        print(f"[ERR COAPA] {exc}")
    return False
