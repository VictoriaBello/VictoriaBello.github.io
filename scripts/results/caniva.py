#!/usr/bin/env python3
"""
Scraper de resultados IGP 1/2/3 desde Caniva (sin login).
"""

import argparse
import hashlib
import json
import re
import time
from datetime import timedelta, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import unquote, urlparse

import requests
from bs4 import BeautifulSoup

SEARCH_URL = "https://www.caniva.com/search"
HEADERS_BASE = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9,de;q=0.8",
}

TARGET_CLASSES = {
    "ipo_1": "IGP 1",
    "ipo_2": "IGP 2",
    "ipo_3": "IGP 3",
}

DATE_RE = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")
INT_RE = re.compile(r"^\d+$")


def parse_date(text: str) -> Optional[str]:
    m = DATE_RE.search(text or "")
    if not m:
        return None
    d, mth, y = m.groups()
    return f"{y}-{mth}-{d}"


def build_api_url(public_result_url: str) -> str:
    parsed = urlparse(public_result_url)
    path = parsed.path.rstrip("/")
    if not path.endswith("/resultAll"):
        path = f"{path}/resultAll"
    return f"{parsed.scheme}://{parsed.netloc}/api{path}"


def fetch_event_results_html(session: requests.Session, event_url: str) -> Optional[str]:
    public_url = event_url.rstrip("/")
    if not public_url.endswith("/resultAll"):
        public_url = f"{public_url}/resultAll"

    try:
        r_init = session.get(public_url, headers=HEADERS_BASE, timeout=45)
        if r_init.status_code != 200:
            return None

        api_url = build_api_url(public_url)
        api_headers = {
            **HEADERS_BASE,
            "X-Requested-With": "XMLHttpRequest",
            "Accept": "application/json",
            "Referer": public_url,
        }
        r_api = session.get(api_url, headers=api_headers, timeout=45)
        if r_api.status_code != 200:
            return None
    except requests.RequestException as e:
        print(f"  ! Error/timeout en {public_url}: {e}")
        return None

    try:
        payload = r_api.json()
    except ValueError:
        return None

    return payload.get("content")


def extract_int(text: str) -> Optional[int]:
    t = (text or "").strip()
    if INT_RE.match(t):
        return int(t)
    return None


def parse_igp_tables(html_content: str, source_url: str) -> List[Dict[str, Any]]:
    soup = BeautifulSoup(html_content, "html.parser")
    results: List[Dict[str, Any]] = []

    for row in soup.select("tbody tr.detailResultRow"):
        row_classes = set(row.get("class", []))
        matched_key = next((k for k in TARGET_CLASSES if k in row_classes), None)
        if not matched_key:
            continue

        table = row.find_parent("table")
        if not table:
            continue

        headers = [
            re.sub(r"\s+", " ", th.get_text(" ", strip=True)).lower()
            for th in table.select("thead th")
        ]
        tds = row.find_all("td", recursive=False)
        if len(tds) < 6 or len(headers) < 6:
            continue

        def col_idx(*candidates: str) -> Optional[int]:
            for cand in candidates:
                for i, h in enumerate(headers):
                    if cand == h:
                        return i
            for cand in candidates:
                if len(cand) <= 1:
                    continue
                for i, h in enumerate(headers):
                    if cand in h:
                        return i
            return None

        idx_rank = col_idx("rang", "rank", "place")
        idx_cat = col_idx("kat.nr", "cat", "nr.")
        idx_handler = col_idx("hundeführer", "handler")
        idx_club = col_idx("verband", "club", "org")
        idx_dog = col_idx("hund", "dog")
        idx_breed = col_idx("rasse", "breed")
        idx_a = col_idx("a")
        idx_b = col_idx("b")
        idx_c = col_idx("c")
        idx_total = col_idx("ges.", "total", "ges")
        idx_grade = col_idx("note", "grade")

        def cell(idx: Optional[int]):
            return tds[idx] if idx is not None and idx < len(tds) else None

        handler_td = cell(idx_handler)
        handler_name = ""
        handler_country = ""
        handler_url = None
        if handler_td:
            a_tag = handler_td.find("a")
            if a_tag:
                handler_name = a_tag.get_text(" ", strip=True)
                handler_url = a_tag.get("href")
            flag_span = handler_td.select_one("span.flag")
            if flag_span:
                m_c = re.search(r"\(([A-Z]{2,3})\)", flag_span.get_text(" ", strip=True))
                if m_c:
                    handler_country = m_c.group(1)
            if not handler_name:
                handler_name = handler_td.get_text(" ", strip=True)

        dog_td = cell(idx_dog)
        dog_name = ""
        dog_url = None
        if dog_td:
            a_tag = dog_td.find("a")
            if a_tag:
                dog_name = a_tag.get_text(" ", strip=True)
                dog_url = a_tag.get("href")
            else:
                dog_name = dog_td.get_text(" ", strip=True)

        a_score = extract_int(cell(idx_a).get_text(strip=True)) if cell(idx_a) else None
        b_score = extract_int(cell(idx_b).get_text(strip=True)) if cell(idx_b) else None
        c_score = extract_int(cell(idx_c).get_text(strip=True)) if cell(idx_c) else None
        total_score = extract_int(cell(idx_total).get_text(strip=True)) if cell(idx_total) else None

        score_valid = (
            a_score is not None
            and b_score is not None
            and c_score is not None
            and total_score is not None
            and (a_score + b_score + c_score == total_score)
        )

        record = {
            "source": "caniva",
            "source_url": source_url,
            "category": TARGET_CLASSES[matched_key],
            "rank": extract_int(cell(idx_rank).get_text(strip=True)) if cell(idx_rank) else None,
            "catalog_no": cell(idx_cat).get_text(strip=True) if cell(idx_cat) else None,
            "handler": handler_name,
            "handler_country": handler_country or None,
            "handler_url": handler_url,
            "club": cell(idx_club).get_text(" ", strip=True) if cell(idx_club) else None,
            "dog": dog_name,
            "dog_url": dog_url,
            "breed": cell(idx_breed).get_text(" ", strip=True) if cell(idx_breed) else None,
            "a": a_score,
            "b": b_score,
            "c": c_score,
            "total": total_score,
            "grade": cell(idx_grade).get_text(" ", strip=True) if cell(idx_grade) else None,
            "score_valid": score_valid,
            **(
                {
                    "computedTotal": a_score + b_score + c_score,
                    "scoreWarning": f"Suma A+B+C = {a_score + b_score + c_score}; total oficial publicado = {total_score}",
                }
                if all(isinstance(v, int) for v in (a_score, b_score, c_score, total_score)) and (a_score + b_score + c_score != total_score)
                else {}
            ),
        }
        results.append(record)

    return results


def discover_archive_events(
    session: requests.Session, since_date: str, max_pages: int = 10
) -> List[Dict[str, str]]:
    found: List[Dict[str, str]] = []
    seen_urls = set()

    # Inicializar cookie de sesión
    session.get(SEARCH_URL, headers=HEADERS_BASE, timeout=45)
    api_url = "https://www.caniva.com/api/event"
    api_headers = {
        **HEADERS_BASE,
        "Accept": "application/json, text/plain, */*",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": SEARCH_URL,
    }

    for page in range(max_pages):
        params = {
            "name": "",
            "start": "",
            "end": "",
            "place": "",
            "zipcode": "",
            "proximity": "50",
            "startUp": "true",
            "eventsPage": "0",
            "eventsScope": "20",
            "eventsSorting": "dateStart.asc",
            "archiveSorting": "dateStart.desc",
            "category[]": "working_dog",
            "archivePage": str(page),
            "archiveScope": "20",
        }
        r = session.get(api_url, params=params, headers=api_headers, timeout=45)
        if r.status_code != 200:
            break

        data = r.json()
        events = data.get("archive", {}).get("events", [])
        if not events:
            break

        stop_paging = False
        for ev in events:
            raw_date = ev.get("dateStart") or ""
            ev_date = raw_date[:10] if len(raw_date) >= 10 else ""
            if ev_date and ev_date < since_date:
                stop_paging = True
                continue

            link = (ev.get("link") or "").rstrip("/")
            if not link:
                continue

            base_url = re.sub(r"/(resultAll|result|info|participants).*$", "", link)
            if base_url in seen_urls:
                continue
            seen_urls.add(base_url)

            found.append(
                {
                    "url": f"{base_url}/resultAll",
                    "date": ev_date,
                    "title": (ev.get("name") or "")[:120],
                }
            )

        if stop_paging:
            break
        time.sleep(0.5)

    return found


def title_from_url(url: str) -> str:
    parts = [p for p in urlparse(url or "").path.split("/") if p]
    if len(parts) >= 3 and parts[0] == "event":
        slug = unquote(parts[2]).replace("-", " ")
        return re.sub(r"\s+", " ", slug).strip()
    return "Caniva Event"


def make_event_id(url: str, category: str, event_date: str) -> str:
    cat_slug = re.sub(r"[^a-z0-9]+", "-", (category or "").lower()).strip("-") or "igp"
    parts = [p for p in urlparse(url or "").path.split("/") if p]
    ev_num = (
        parts[1]
        if len(parts) >= 2 and parts[0] == "event" and parts[1].isdigit()
        else hashlib.sha1((url or "").encode("utf-8")).hexdigest()[:8]
    )
    return f"caniva-{ev_num}-{cat_slug}-{event_date or 'nodate'}"


def group_into_events(
    records: List[Dict[str, Any]], titles_by_url: Optional[Dict[str, str]] = None
) -> List[Dict[str, Any]]:
    titles_by_url = titles_by_url or {}
    groups: Dict[str, Dict[str, Any]] = {}
    for r in records:
        if isinstance(r.get("podium"), list):
            if r.get("id"):
                groups[r["id"]] = r
            continue
        url = r.get("source_url") or ""
        cat = r.get("category") or ""
        ev_date = r.get("event_date") or ""
        eid = make_event_id(url, cat, ev_date)
        if eid not in groups:
            groups[eid] = {
                "id": eid,
                "league": "",
                "scope": "international",
                "category": cat,
                "title": titles_by_url.get(url) or title_from_url(url),
                "date": ev_date,
                "location": "",
                "source": "Caniva",
                "link": url,
                "podium": [],
            }
        podium_entry: Dict[str, Any] = {
            "place": r.get("rank"),
            "handler": r.get("handler") or "",
            "country": r.get("handler_country") or "",
            "dog": r.get("dog") or "",
            "breed": r.get("breed") or "",
            "a": r.get("a"),
            "b": r.get("b"),
            "c": r.get("c"),
            "total": r.get("total"),
            "rating": r.get("grade") or "",
        }
        for opt in ("computedTotal", "scoreWarning", "handler_url", "dog_url", "club", "catalog_no"):
            if r.get(opt) is not None:
                podium_entry[opt] = r[opt]
        groups[eid]["podium"].append(podium_entry)

    for ev in groups.values():
        ev["podium"].sort(key=lambda x: (x.get("place") is None, x.get("place") or 9999))

    return sorted(
        groups.values(),
        key=lambda e: (e.get("date") or "", e.get("id") or ""),
        reverse=True,
    )


def merge_into_json(
    out_path: Path,
    new_records: List[Dict[str, Any]],
    titles_by_url: Optional[Dict[str, str]] = None,
) -> None:
    existing: List[Dict[str, Any]] = []
    if out_path.exists():
        with out_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                existing = data

    by_id: Dict[str, Dict[str, Any]] = {}
    for ev in group_into_events(existing):
        by_id[ev["id"]] = ev
    for ev in group_into_events(new_records, titles_by_url):
        by_id[ev["id"]] = ev

    merged = sorted(
        by_id.values(),
        key=lambda e: (e.get("date") or "", e.get("id") or ""),
        reverse=True,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)
        f.write("\n")


def main():
    parser = argparse.ArgumentParser()
    default_since = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    parser.add_argument("--since", default=default_since, help="Fecha mínima YYYY-MM-DD (default: últimos 30 días)")
    parser.add_argument("--max-pages", type=int, default=2, help="Máximo de páginas del archive (default: 2)")
    parser.add_argument("--event-url", help="Probar un solo evento (/resultAll)")
    parser.add_argument("--out", default="data/results_caniva.json", help="Archivo JSON de salida")
    args = parser.parse_args()

    session = requests.Session()
    all_records: List[Dict[str, Any]] = []

    if args.event_url:
        events = [{"url": args.event_url, "date": "", "title": args.event_url}]
    else:
        events = discover_archive_events(session, args.since, args.max_pages)

    print(f"Eventos candidatos IGP: {len(events)}")
    for ev in events:
        url = ev["url"]
        html_content = fetch_event_results_html(session, url)
        if not html_content:
            continue
        recs = parse_igp_tables(html_content, url)
        if recs:
            for r in recs:
                r["event_date"] = ev.get("date") or None
                r["fetched_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
            all_records.extend(recs)
            print(f"  + {len(recs)} filas IGP desde {url}")
        time.sleep(0.5)

    if not all_records:
        print("Sin registros nuevos de IGP 1/2/3.")
        return

    invalid = [r for r in all_records if not r["score_valid"]]
    if invalid:
        print(f"Advertencia: {len(invalid)} fila(s) no cumplen A+B+C==Total.")

    out_path = Path(args.out)
    titles_by_url = {ev["url"]: ev["title"] for ev in events if ev.get("url") and ev.get("title")}
    merge_into_json(out_path, all_records, titles_by_url)
    print(f"Guardados {len(all_records)} registro(s) en {out_path}")


if __name__ == "__main__":
    main()
