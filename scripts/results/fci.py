from __future__ import annotations

from typing import Any
from bs4 import BeautifulSoup


def parse_fci_results_html(html: str, year: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    tables = [t for t in soup.find_all("table") if len(t.find_all("tr")) > 3]
    records: list[dict[str, Any]] = []

    for t_idx, table in enumerate(tables):
        rows = table.find_all("tr")
        headers = [th.get_text(" ", strip=True) for th in rows[0].find_all(["th", "td"])]
        for r_idx, tr in enumerate(rows[1:], start=1):
            cells = [td.get_text(" ", strip=True) for td in tr.find_all(["th", "td"])]
            if not any(cells):
                continue
            row_map = {
                (headers[i] if i < len(headers) and headers[i] else f"col_{i}"): val
                for i, val in enumerate(cells)
            }
            records.append(
                {
                    "id": f"fci-{year}-t{t_idx}-r{r_idx}",
                    "source": "fci",
                    "league": "FCI",
                    "year": str(year),
                    "data": row_map,
                }
            )
    return records


def upsert_fci_results(existing: list[dict[str, Any]], incoming: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], bool]:
    by_id = {rec["id"]: dict(rec) for rec in existing if rec.get("id")}
    changed = False

    for rec in incoming:
        rec_id = rec.get("id")
        if not rec_id:
            continue
        if rec_id not in by_id:
            by_id[rec_id] = dict(rec)
            changed = True
        elif by_id[rec_id] != rec:
            merged = dict(by_id[rec_id])
            for k, v in rec.items():
                if v not in (None, "", [], {}):
                    merged[k] = v
            if merged != by_id[rec_id]:
                by_id[rec_id] = merged
                changed = True

    return list(by_id.values()), changed
