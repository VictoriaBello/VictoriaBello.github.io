import argparse
from datetime import datetime
import io
import json
import re
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

import requests

API_URL = "https://back.clubpoa.com.ar/sistema/noticias/all"
RESULTS_PATH = Path("data/results_poa.json")
MIN_YEAR = datetime.now().year

KEYWORDS = ("adiestramiento", "igp", "selectiv", "campeonato arg")
IGNORE_WORDS = ("escuela", "aranceles", "programa", "programacion", "catalogo", "reprogramacion", "pelo corto", "pelo largo", "grupos")
ALLOWED_CATS = ("IGP 3", "IGP 2", "IGP 1")


def normalize_url(raw_url: str) -> str:
    raw_url = raw_url.replace("back.clubpoa.com.ar//", "back.clubpoa.com.ar/")
    parts = urlsplit(raw_url)
    return urlunsplit((parts.scheme, parts.netloc, quote(parts.path), parts.query, parts.fragment))


def to_score(val):
    if val is None:
        return None
    s = str(val).strip()
    if s in ("", "-"):
        return None
    if re.fullmatch(r"\d+", s):
        return int(s)
    if s.lower().startswith("desc"):
        return "Desc"
    return s


def norm_cat(text: str) -> str | None:
    m = re.search(r"(?i)\bIGP\s*([123])\b", text)
    return f"IGP {m.group(1)}" if m else None


def parse_pdf(content: bytes) -> dict[str, list[dict]]:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(content))
    full = "\n".join((p.extract_text() or "") for p in reader.pages)

    # Formato 2025+: Puesto GUIA RAZA EJEMPLAR REGION SECCION A SECCION B SECCION C TOTAL
    header_re = r"Puesto\s+GUIA\s+RAZA\s+EJEMPLAR\s+REGION\s+SECCION\s+A\s+SECCION\s+B\s+SECCION\s+C\s+TOTAL"
    blocks = re.split(header_re, full)
    if len(blocks) < 2:
        return {}

    cats_order = ["IGP 3", "IGP 1"]
    out: dict[str, list[dict]] = {}
    for idx, block in enumerate(blocks[1:3]):
        cat = cats_order[idx]
        rows = []
        for line in block.splitlines():
            m = re.match(
                r"^\s*(\d+(?:ro|do|ero|to))?\s*(.+?)\s+"
                r"(OVEJERO ALEMAN|ROTTWEILER|MALINOIS|LABRADOR RETRIEVER)\s+"
                r"(.+?)\s+(\d+|Desc\.?)\s+(\d+|Desc\.?)\s+(\d+|Desc\.?)\s+(\d+)?\s*$",
                line,
                re.IGNORECASE,
            )
            if not m:
                continue
            place_raw, handler, breed, dog_region, a, b, c, total = m.groups()
            rows.append({
                "place": int(re.sub(r"\D", "", place_raw)) if place_raw else None,
                "handler": handler.strip().title(),
                "country": "AR",
                "dog": dog_region.strip().title(),
                "breed": breed.strip().title(),
                "a": to_score(a),
                "b": to_score(b),
                "c": to_score(c),
                "total": int(total) if total else None,
                "rating": "Desc" if "desc" in f"{a} {b} {c}".lower() else "",
            })
        if rows:
            out[cat] = rows
    return out


def parse_xlsx(content: bytes) -> dict[str, list[dict]]:
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
    ws = wb.active
    out: dict[str, list[dict]] = {}
    current_cat: str | None = None

    for row in ws.iter_rows(values_only=True):
        vals = [c for c in row if c is not None and str(c).strip() != ""]
        if not vals:
            continue
        joined = " ".join(str(v) for v in vals)

        # Detectar encabezado de fecha/categoría (evitar tabla resumen de "CAMPEONES")
        upper = joined.upper()
        if "CAMPEONES ARGENTINOS" in upper:
            current_cat = None
            continue
        if "FECHA" in upper and "CATEGORIA" in upper:
            current_cat = norm_cat(upper)
            continue
        if not current_cat or current_cat not in ALLOWED_CATS:
            continue

        # Fila de competidor: empieza con puesto (ej. "1°", "2°")
        first = str(vals[0]).strip()
        if not re.match(r"^\d+[°º]?$", first):
            continue

        place = int(re.sub(r"\D", "", first))
        # Estructura esperada: puesto, sorteo, guia, ejemplar, region, a, cal_a, b, cal_b, c, cal_c, total, cal_total
        nums = [v for v in vals[1:] if isinstance(v, (int, float))]
        strings = [str(v).strip() for v in vals[1:] if isinstance(v, str)]
        if len(strings) < 2 or len(nums) < 1:
            continue

        handler = strings[0].title()
        dog = strings[1].title()
        a = int(nums[1]) if len(nums) >= 5 else to_score(nums[0] if nums else None)
        b = int(nums[2]) if len(nums) >= 5 else None
        c = int(nums[3]) if len(nums) >= 5 else None
        total = int(nums[4]) if len(nums) >= 5 else int(nums[-1])
        rating = strings[-1] if strings[-1].upper() in ("EXC", "V", "MB", "SG", "B", "G", "SUF", "BFR", "INSUF", "M", "DESC") else ""

        out.setdefault(current_cat, []).append({
            "place": place,
            "handler": handler,
            "country": "AR",
            "dog": dog,
            "breed": "Ovejero Alemán",
            "a": a,
            "b": b,
            "c": c,
            "total": total,
            "rating": rating,
        })
    return out


_OCR_READER = None


def _get_ocr_reader():
    global _OCR_READER
    if _OCR_READER is None:
        import easyocr
        _OCR_READER = easyocr.Reader(["es", "en"], gpu=False, verbose=False)
    return _OCR_READER


def parse_image_ocr(content: bytes) -> dict[str, list[dict]]:
    reader = _get_ocr_reader()
    results = reader.readtext(content, detail=1, paragraph=False)

    lines: dict[int, list[tuple[float, str]]] = {}
    for bbox, text, _conf in results:
        y = round(bbox[0][1] / 18) * 18
        lines.setdefault(y, []).append((bbox[0][0], text.strip()))

    out: dict[str, list[dict]] = {}
    current_cat: str | None = None
    next_place: int = 1

    for y in sorted(lines):
        cells = [t.strip("_ ").strip() for _, t in sorted(lines[y]) if t.strip("_ ").strip()]
        if not cells:
            continue
        joined = " | ".join(cells)

        if re.search(r"(?i)RESULTADOS\s+DE\s+LA\s+FECHA", joined):
            current_cat = norm_cat(joined)
            next_place = 1
            continue
        if not current_cat or current_cat not in ALLOWED_CATS:
            continue
        if re.search(r"(?i)Puesto|Ejemplar|Campe[oó]n\s+Categor", joined):
            continue

        # Buscar índice de la columna país ("Argentina")
        pais_idx = next((i for i, c in enumerate(cells) if "argentina" in c.lower()), None)
        if pais_idx is None or pais_idx < 2:
            continue

        left = cells[:pais_idx]
        # Quitar columna puesto si vino al principio (ej. "2", "3", "ô")
        if len(left) >= 3 and len(left[0]) <= 2:
            left = left[1:]
        handler = left[0].strip()
        dog = " ".join(left[1:]).strip()
        right = cells[pais_idx + 1 :]

        if any("descalificado" in r.lower() for r in right):
            out.setdefault(current_cat, []).append({
                "place": None,
                "handler": handler,
                "country": "AR",
                "dog": dog,
                "breed": "Ovejero Alemán",
                "a": "Desc",
                "b": "Desc",
                "c": "Desc",
                "total": None,
                "rating": "Desc",
            })
            continue

        # Extraer los 4 puntajes (A, B, C, Total + rating)
        scores = []
        for r in right:
            m = re.match(r"^(\d+)\s*([A-Za-z]+)?$", r)
            if m:
                scores.append((int(m.group(1)), (m.group(2) or "").upper()))
        if len(scores) >= 4:
            a, b, c, total = scores[0][0], scores[1][0], scores[2][0], scores[3][0]
            rating = scores[3][1]
            out.setdefault(current_cat, []).append({
                "place": next_place,
                "handler": handler,
                "country": "AR",
                "dog": dog,
                "breed": "Ovejero Alemán",
                "a": a,
                "b": b,
                "c": c,
                "total": total,
                "rating": rating,
            })
            next_place += 1

    return out


def validate_totals(items: list[dict]) -> None:
    for block in items:
        for r in block.get("podium", []):
            a, b, c, total = r.get("a"), r.get("b"), r.get("c"), r.get("total")
            if all(isinstance(v, int) for v in (a, b, c, total)) and (a + b + c != total):
                calc = a + b + c
                r["computedTotal"] = calc
                r["scoreWarning"] = f"Suma A+B+C = {calc}; total oficial publicado = {total}"
                print(
                    f"[WARN] Suma no coincide en {block['id']} | "
                    f"puesto {r.get('place')} {r.get('handler')}: "
                    f"{a} + {b} + {c} = {calc} != {total}"
                )


def fetch_poa_results(min_year: int = MIN_YEAR) -> list[dict]:
    resp = requests.get(API_URL, timeout=20)
    resp.raise_for_status()
    items = resp.json() if isinstance(resp.json(), list) else resp.json().get("data", [])

    collected: list[dict] = []
    for x in items:
        date_str = (x.get("desde") or "")[:10]
        if not date_str or int(date_str[:4]) < min_year:
            continue

        titulo = (x.get("titulo") or "").strip()
        extracto = (x.get("extracto") or "").strip()
        gal = x.get("galerias") or []
        files = [f for g in gal for f in (g.get("files") or [])]
        if not files:
            continue

        haystack = (titulo + " " + " ".join(str(f.get("name", "")) for f in files)).lower()
        if not any(k in haystack for k in KEYWORDS):
            continue
        if any(w in titulo.lower() for w in IGNORE_WORDS):
            continue

        year = int(date_str[:4])
        slug_base = f"poa-{year}-{x.get('id')}"
        merged_cats: dict[str, list[dict]] = {}

        for f in files:
            name = str(f.get("name") or "").lower()
            raw_url = f.get("url")
            if not raw_url:
                continue
            url = normalize_url(raw_url)
            try:
                content = requests.get(url, timeout=30).content
            except requests.RequestException as exc:
                print(f"[WARN] No se pudo bajar {url}: {exc}")
                continue

            if name.endswith(".pdf"):
                parsed = parse_pdf(content)
            elif name.endswith(".xlsx"):
                parsed = parse_xlsx(content)
            elif name.endswith((".jfif", ".jpg", ".jpeg", ".png")):
                parsed = parse_image_ocr(content)
            else:
                continue

            for cat, rows in parsed.items():
                if cat in ALLOWED_CATS and rows:
                    merged_cats.setdefault(cat, []).extend(rows)

        for cat, podium in merged_cats.items():
            collected.append({
                "id": f"{slug_base}-{cat.lower().replace(' ', '')}",
                "league": "POA",
                "category": cat,
                "year": year,
                "date": date_str,
                "location": {"es": extracto or "Argentina", "en": extracto or "Argentina"},
                "title": {"es": titulo, "en": titulo},
                "source": "Club POA",
                "link": x.get("url") or API_URL,
                "podium": podium,
            })

    return collected


def merge_into_results(new_items: list[dict], min_year: int = MIN_YEAR) -> None:
    existing = json.loads(RESULTS_PATH.read_text(encoding="utf-8")) if RESULTS_PATH.exists() else []
    by_id: dict[str, dict] = {}
    without_id: list[dict] = []
    for e in existing:
        if e.get("id"):
            by_id[e["id"]] = e
        else:
            without_id.append(e)
    for item in new_items:
        by_id[item["id"]] = item
    combined = list(by_id.values()) + without_id
    RESULTS_PATH.write_text(json.dumps(combined, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"POA 2025+: {len(new_items)} bloques actualizados | Total en {RESULTS_PATH}: {len(combined)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Scraper de resultados POA (2025+) usando PDF, Excel y OCR.")
    parser.add_argument("--since-year", type=int, default=MIN_YEAR, help="Año mínimo a procesar (default: año actual)")
    parser.add_argument("--dry-run", action="store_true", help="Ejecuta el scraper y validaciones sin modificar data/results_poa.json")
    args = parser.parse_args()

    items = fetch_poa_results(min_year=args.since_year)
    for it in items:
        print(f"- {it['id']} | {it['year']} | {it['category']} | {len(it['podium'])} filas | {it['title']['es']}")
    validate_totals(items)
    if args.dry_run:
        print(f"[DRY-RUN] {len(items)} bloques procesados; no se modificó {RESULTS_PATH}")
    else:
        merge_into_results(items, min_year=args.since_year)


if __name__ == "__main__":
    main()
