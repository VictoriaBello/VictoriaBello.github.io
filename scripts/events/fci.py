import io
import re
from datetime import datetime
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

from scripts.common.events import HEADERS, upsert_event_record

FCI_SCHEDULES_URL = "https://www.fci.be/schedules/championships.aspx"
FCI_FALLBACK_PDF_URL = "https://www.fci.be/medias/FCI-CAL-CHA-2026-2029-23846.pdf"

DATE_PAIR_RE = re.compile(
    r"(\d{2}/\d{2}/\d{4})\s+(\d{2}/\d{2}/\d{4})\s+(.+)"
)


def _parse_date(dmy: str) -> str:
    return datetime.strptime(dmy, "%d/%m/%Y").strftime("%Y-%m-%d")


def _find_pdf_url() -> str:
    try:
        r = requests.get(FCI_SCHEDULES_URL, headers=HEADERS, timeout=20)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if ".pdf" in href.lower() and ("cal" in href.lower() or "cha" in href.lower()):
                return urljoin(FCI_SCHEDULES_URL, href)
    except Exception:
        pass
    return FCI_FALLBACK_PDF_URL


def parse_fci_calendar_pdf(pdf_bytes: bytes, source_url: str) -> list[dict]:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    full_text = "\n".join((p.extract_text() or "") for p in reader.pages)
    lines = [" ".join(ln.split()) for ln in full_text.splitlines() if ln.strip()]

    events: list[dict] = []
    current_discipline = ""
    pending_urls: list[str] = []

    allowed_sections = {
        "utility dogs": "Utility Dogs",
        "tracking dogs": "Tracking Dogs",
        "rescue dogs": "Rescue Dogs",
        "rescue dog teams": "Rescue Dog Teams",
    }
    stop_sections = (
        "agility",
        "dogdance",
        "mondioring",
        "coursing",
        "grooming",
        "hunting",
        "pointers",
        "sled",
        "canicross",
    )
    current_url = ""

    for ln in lines:
        lower = ln.lower()

        if lower.startswith(("http://", "https://", "www.")):
            candidate = ln if ln.startswith("http") else f"https://{ln}"
            if not any(bad in candidate.lower() for bad in ("agility", "dogdance", "eoagility")):
                current_url = candidate
            continue

        if lower in allowed_sections:
            current_discipline = allowed_sections[lower]
            pending_urls.clear()
            continue

        if any(lower.startswith(s) for s in stop_sections) and "world championship" not in lower:
            current_discipline = ""
            current_url = ""
            continue

        m = DATE_PAIR_RE.search(ln)
        if m and current_discipline:
            start_iso = _parse_date(m.group(1))
            end_iso = _parse_date(m.group(2))
            prefix = ln[: m.start()].strip()
            location = m.group(3).strip()
            if "rescue dogs world championship" in prefix.lower():
                current_discipline = "Rescue Dogs"
            elif "rescue dog teams world championship" in prefix.lower():
                current_discipline = "Rescue Dog Teams"
            year = start_iso[:4]
            title = f"FCI {current_discipline} World Championship {year}"
            event_id = f"fci-{current_discipline.lower().replace(' ', '-')}-{start_iso}"
            link = current_url or (pending_urls[-1] if pending_urls else source_url)

            events.append(
                {
                    "id": event_id,
                    "title": title,
                    "league": "FCI",
                    "country": "INT",
                    "city": location,
                    "startDate": start_iso,
                    "endDate": end_iso,
                    "category": current_discipline,
                    "source": "FCI",
                    "link": link,
                }
            )
            current_url = ""
            pending_urls.clear()

    return events


def update_fci_events(events: list[dict]) -> bool:
    changed = False
    try:
        pdf_url = _find_pdf_url()
        r = requests.get(pdf_url, headers=HEADERS, timeout=25)
        r.raise_for_status()
        parsed = parse_fci_calendar_pdf(r.content, pdf_url)
        by_id = {e.get("id"): i for i, e in enumerate(events) if e.get("id")}
        for ev in parsed:
            ev_id = ev["id"]
            if ev_id in by_id:
                idx = by_id[ev_id]
                merged, ev_changed = upsert_event_record(events[idx], ev)
                if ev_changed:
                    events[idx] = merged
                    changed = True
            else:
                events.append(ev)
                by_id[ev_id] = len(events) - 1
                changed = True
        print(f"[FCI EVENTS] {len(parsed)} campeonatos parseados desde {pdf_url} | changed={changed}")
    except Exception as exc:
        print(f"[ERR FCI EVENTS] {exc}")
    return changed
