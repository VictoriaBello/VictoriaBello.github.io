import json
import re
from datetime import date
from pathlib import Path

import requests
from bs4 import BeautifulSoup

EVENTS_PATH = Path("data/events.json")
HEADERS = {"User-Agent": "Mozilla/5.0"}


def fetch_text(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    return " ".join(soup.get_text(" ", strip=True).split())


def parse_wusv_judges(text: str) -> dict | None:
    patterns = {
        "head": r"Oberrichter(?:/\s*Head Judge)?:?\s*([^/]+?\([A-Za-z]+\))",
        "tracking": r"Fährten(?:aufsicht|beauftragter)(?:/\s*Tracking Commissioner)?:?\s*([^/]+?\([A-Za-z]+\)|NN)",
        "a": r"Abteilung(?:/\s*Section)?\s*A(?:\s*/\s*Section A)?:?\s*([^/]+?\([A-Za-z]+\))",
        "b": r"Abteilung(?:/\s*Section)?\s*B(?:\s*/\s*Section B)?:?\s*([^/]+?\([A-Za-z]+\))",
        "c": r"Abteilung(?:/\s*Section)?\s*C(?:\s*/\s*Section C)?:?\s*([^/]+?\([A-Za-z]+\))",
    }
    judges = {}
    for key, pat in patterns.items():
        m = re.search(pat, text)
        if m:
            judges[key] = m.group(1).strip()
    return judges if judges else None


def main() -> None:
    today = date.today().isoformat()
    events = json.loads(EVENTS_PATH.read_text(encoding="utf-8"))
    changed = False

    for ev in events:
        if ev.get("endDate", "") < today or not ev.get("link"):
            continue

        if ev.get("league") == "WUSV" and "wusv.org" in ev["link"]:
            try:
                text = fetch_text(ev["link"])
                new_judges = parse_wusv_judges(text)
                if new_judges and new_judges != ev.get("judges"):
                    ev["judges"] = new_judges
                    changed = True
                    print(f"[UPDATED] {ev['id']} -> {new_judges}")
            except Exception as exc:
                print(f"[ERR] {ev['id']}: {exc}")

    if changed:
        EVENTS_PATH.write_text(
            json.dumps(events, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print("data/events.json actualizado.")
    else:
        print("Sin cambios en jueces.")


if __name__ == "__main__":
    main()
