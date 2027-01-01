from __future__ import annotations

from typing import Any
from bs4 import BeautifulSoup


def parse_fca_kca_results_html(html: str, source: str, year: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    tables = [t for t in soup.find_all("table") if len(t.find_all("tr")) > 1]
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
                    "id": f"{source}-{year}-t{t_idx}-r{r_idx}",
                    "source": source,
                    "league": source.upper(),
                    "year": str(year),
                    "data": row_map,
                }
            )
    return records
