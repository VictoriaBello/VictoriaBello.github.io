from scripts.results.fci import parse_fci_results_html, upsert_fci_results
from scripts.results.caniva import main as run_caniva_results
from scripts.results.poa import main as run_poa_results
from scripts.results.rsv2000 import main as run_rsv2000_results
from scripts.results.cbkc import main as run_cbkc_results
from scripts.results.missing import report_missing_results
import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.common.events import HEADERS, fetch_text
from scripts.events.cbkc import update_cbkc_events
from scripts.events.cbpa import update_cbpa_events
from scripts.events.coapa import update_coapa_events
from scripts.events.poa import update_poa_events, update_poa_news
from scripts.events.rsv2000 import update_rsv2000_events
from scripts.events.fci import update_fci_events
from scripts.events.fca_kca import update_fca_kca_events
from scripts.events.wusv import update_wusv_judges

EVENTS_PATH = Path("data/events.json")
NEWS_PATH = Path("data/news.json")
FCI_CHAMPIONSHIPS_URL = "https://www.fci.be/schedules/championships.aspx"
FCI_RESULTS_URL = "https://www.fci.be/Results/SearchResults.aspx?type=1"
OVEMAN_URL = "https://oveman.cl/"


def check_fci_championships() -> None:
    try:
        r = requests.get(FCI_CHAMPIONSHIPS_URL, headers=HEADERS, timeout=20)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        count = 0
        for a in soup.find_all("a", href=True):
            text = " ".join(a.get_text(" ", strip=True).split())
            href = urljoin(FCI_CHAMPIONSHIPS_URL, a["href"])
            if any(k in text.lower() or k in href.lower() for k in ("igp", "working", "utility", "tracking", "2026", "2027")):
                count += 1
        print(f"[FCI CHECK] {count} links de campeonatos detectados.")
    except Exception as exc:
        print(f"[ERR FCI CHAMPIONSHIPS] {exc}")


def check_fci_results(year: str) -> None:
    try:
        s = requests.Session()
        r = s.get(FCI_RESULTS_URL, headers=HEADERS, timeout=20)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")

        def hidden(name: str) -> str:
            el = soup.find("input", {"name": name})
            return el.get("value", "") if el else ""

        payload = {
            "__EVENTTARGET": "ctl00$ContentPlaceHolder1$AnneeDropDownList",
            "__EVENTARGUMENT": "",
            "__LASTFOCUS": "",
            "__VIEWSTATE": hidden("__VIEWSTATE"),
            "__VIEWSTATEGENERATOR": hidden("__VIEWSTATEGENERATOR"),
            "__EVENTVALIDATION": hidden("__EVENTVALIDATION"),
            "ctl00$ContentPlaceHolder1$AnneeDropDownList": year,
        }
        r2 = s.post(FCI_RESULTS_URL, data=payload, headers=HEADERS, timeout=25)
        r2.raise_for_status()
        records = parse_fci_results_html(r2.text, year)
        out_path = Path("data/results_fci.json")
        existing = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else []
        merged, changed = upsert_fci_results(existing, records)
        if changed:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[FCI RESULTS {year}] HTTP {r2.status_code} | {len(records)} filas | changed={changed}")
    except Exception as exc:
        print(f"[ERR FCI RESULTS {year}] {exc}")


def check_oveman() -> None:
    try:
        text = fetch_text(OVEMAN_URL)
        hits = len(re.findall(r"adiestramiento|chilcoa|coapa", text, flags=re.I))
        print(f"[OVEMAN CHECK] HTTP 200 | {hits} menciones de adiestramiento/CHILCOA/COAPA.")
    except Exception as exc:
        print(f"[ERR OVEMAN] {exc}")


def main() -> None:
    events = json.loads(EVENTS_PATH.read_text(encoding="utf-8"))
    news = json.loads(NEWS_PATH.read_text(encoding="utf-8"))

    ev_changed = (
        update_wusv_judges(events)
        | update_poa_events(events)
        | update_cbkc_events(events)
        | update_cbpa_events(events)
        | update_rsv2000_events(events)
        | update_coapa_events(events)
        | update_fci_events(events)
        | update_fca_kca_events(str(EVENTS_PATH))
    )
    nw_changed = update_poa_news(news)

    check_fci_championships()
    check_fci_results(str(date.today().year))
    for name, fn in [
        ("CANIVA RESULTS", run_caniva_results),
        ("POA RESULTS", run_poa_results),
        ("RSV2000 RESULTS", run_rsv2000_results),
        ("CBKC RESULTS", run_cbkc_results),
    ]:
        try:
            fn()
        except Exception as exc:
            print(f"[ERR {name}] {exc}")
    check_oveman()
    report_missing_results(events)

    if ev_changed:
        events.sort(key=lambda r: r.get("startDate", ""))
        EVENTS_PATH.write_text(json.dumps(events, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("data/events.json actualizado.")
    if nw_changed:
        news.sort(key=lambda r: r.get("date", ""), reverse=True)
        NEWS_PATH.write_text(json.dumps(news, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("data/news.json actualizado.")
    if not ev_changed and not nw_changed:
        print("Sin novedades.")


if __name__ == "__main__":
    main()
