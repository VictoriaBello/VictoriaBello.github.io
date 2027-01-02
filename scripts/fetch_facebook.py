import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.common.facebook import (
    extract_images,
    run_actor,
    run_ocr_on_url,
    sanitize_text_urls,
)

PAGE_URLS = [
    "https://www.facebook.com/rsvglobalbuenosairesargentina",
    "https://www.facebook.com/rsvglobal.live",
    "https://www.facebook.com/CBKCOficial",
]

GROUP_URLS = [
    "https://www.facebook.com/groups/2907105262864444",
    "https://www.facebook.com/groups/acrr.argentina",
]

OUTPUT_FILE = Path("data/facebook_posts.json")

NOISE_KEYWORDS = (
    "feliz navidad",
    "felices fiestas",
    "feliz año",
    "feliz ano",
    "feliz dia",
    "feliz día",
    "buen comienzo",
    "feliz natal",
    "boas festas",
    "ano-novo",
    "ano novo",
    "próspero ano",
    "prospero ano",
)

RANKING_KEYWORDS = ("ranking", "n°1", "nº1", "1°", "podio", "pódio", "campeón", "campeon", "campeão", "campeao")
RESULT_KEYWORDS = (
    "resultado", "resultados", "puntaje", "puntuación", "calificación",
    "exposici", "exposição", "exposicao", "sieger", "klubsieger", "igp", "bh", "zdp",
    "olimpíadas", "olimpiadas",
)
ANNOUNCEMENT_KEYWORDS = (
    "comunicado", "fe de erratas", "reglamento", "regulamento",
    "asamblea", "assembleia", "inscripci", "inscriç", "inscric",
    "fecha", "data", "juez", "juiz", "juízes", "juizes", "figurante",
    "homologação", "homologacao",
)


EVENT_ANNOUNCEMENT_HINTS = (
    "juízes confirmados",
    "juizes confirmados",
    "programação especial",
    "programacao especial",
    "acontecem de",
    "acontece de",
    "tudo isso de",
)


def classify_post(text: str, has_images: bool) -> str | None:
    t = text.lower()
    if any(k in t for k in NOISE_KEYWORDS) and not any(k in t for k in RANKING_KEYWORDS + RESULT_KEYWORDS):
        return None
    if any(k in t for k in RANKING_KEYWORDS):
        return "ranking"
    if any(k in t for k in EVENT_ANNOUNCEMENT_HINTS):
        return "announcement"
    if any(k in t for k in RESULT_KEYWORDS):
        return "result"
    if any(k in t for k in ANNOUNCEMENT_KEYWORDS):
        return "announcement"
    return "image_pending_ocr" if has_images else None


def normalize_posts(items: list[dict], source_type: str, enable_ocr: bool = False) -> list[dict]:
    results = []
    for item in items:
        text = sanitize_text_urls((item.get("text") or "").strip())
        images = extract_images(item)
        if not text and not images:
            continue
        category = classify_post(text, bool(images))
        if category is None:
            continue
        ocr_text = ""
        if enable_ocr and category == "image_pending_ocr" and images:
            parts = [run_ocr_on_url(u) for u in images]
            ocr_text = "\n".join(p for p in parts if p)
            if ocr_text:
                new_cat = classify_post(f"{text}\n{ocr_text}", True)
                if new_cat and new_cat != "image_pending_ocr":
                    category = new_cat
        post = {
            "source_type": source_type,
            "category": category,
            "source_url": item.get("facebookUrl") or item.get("pageName") or "",
            "post_url": item.get("url") or item.get("topLevelUrl") or "",
            "text": text,
            "images": images,
            "time": item.get("time") or item.get("timestamp") or "",
            "likes": item.get("likes") or item.get("likesCount") or 0,
            "comments": item.get("comments") or item.get("commentsCount") or 0,
        }
        if ocr_text:
            post["ocr_text"] = ocr_text
        results.append(post)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Scraper de posts de Facebook vía Apify.")
    parser.add_argument("--limit", type=int, default=5, help="Límite de posts por fuente (default: 5)")
    parser.add_argument("--ocr", action="store_true", help="Ejecutar EasyOCR en posts con category=image_pending_ocr")
    args = parser.parse_args()

    all_posts: list[dict] = []

    if PAGE_URLS:
        raw_pages = run_actor(
            "apify~facebook-posts-scraper",
            {
                "startUrls": [{"url": u} for u in PAGE_URLS],
                "resultsLimit": args.limit,
            },
        )
        all_posts.extend(normalize_posts(raw_pages, "page", enable_ocr=args.ocr))

    if GROUP_URLS:
        raw_groups = run_actor(
            "apify~facebook-groups-scraper",
            {
                "startUrls": [{"url": u} for u in GROUP_URLS],
                "resultsLimit": args.limit,
            },
        )
        all_posts.extend(normalize_posts(raw_groups, "group", enable_ocr=args.ocr))

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(all_posts),
        "posts": all_posts,
    }
    OUTPUT_FILE.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Guardados {len(all_posts)} posts en {OUTPUT_FILE}")
    upserted = upsert_facebook_events(all_posts)
    if upserted:
        print(f"Eventos de Facebook actualizados en data/events.json: {upserted}")




import re
import json

PT_MONTHS = {
    "janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3, "abril": 4,
    "maio": 5, "junho": 6, "julho": 7, "agosto": 8, "setembro": 9,
    "outubro": 10, "novembro": 11, "dezembro": 12,
}


def parse_cbkc_facebook_event(post: dict) -> dict | None:
    """Extrae un evento CBKC estructurado de un post de CBKCOficial si tiene fecha y lugar."""
    if "cbkcoficial" not in (post.get("source_url") or "").lower():
        return None
    raw_text = (post.get("text") or "").strip()
    t = raw_text.lower()
    if "olimpíadas cbkc" not in t and "olimpiadas cbkc" not in t:
        return None

    m_date = re.search(
        r"(?:de\s+)?(\d{1,2})\s*(?:a|e|até)\s*(\d{1,2})\s+de\s+([a-zç]+)\s+de\s+(20\d{2})",
        t,
    )
    if not m_date:
        return None
    d_start, d_end, month_name, year = m_date.groups()
    month = PT_MONTHS.get(month_name)
    if not month:
        return None
    iso_date = f"{year}-{month:02d}-{int(d_start):02d}"

    loc_match = re.search(r"no\s+([^\n.]+)", raw_text, flags=re.IGNORECASE)
    location = loc_match.group(1).strip().rstrip(",") if loc_match else "Brasil"

    title_str = f"Olimpíadas CBKC {year} ({d_start}-{d_end}/{month:02d})"
    return {
        "id": f"cbkc-fb-olimpiadas-{year}",
        "league": "CBKC",
        "type": "international",
        "country": "BR",
        "date": iso_date,
        "title": {"es": title_str, "en": title_str, "pt": title_str},
        "location": {"es": location, "en": location, "pt": location},
        "source": "CBKC (Facebook)",
        "link": post.get("post_url") or post.get("source_url") or "",
    }


def upsert_facebook_events(posts: list[dict], events_path: Path = Path("data/events.json")) -> int:
    """Agrega o actualiza eventos extraídos de Facebook en data/events.json."""
    if not events_path.exists():
        return 0
    events = json.loads(events_path.read_text(encoding="utf-8"))
    by_id = {e.get("id"): e for e in events if e.get("id")}
    added_or_updated = 0
    for post in posts:
        ev = parse_cbkc_facebook_event(post)
        if not ev:
            continue
        existing = by_id.get(ev["id"])
        if existing != ev:
            if existing:
                events[events.index(existing)] = ev
            else:
                events.append(ev)
            by_id[ev["id"]] = ev
            added_or_updated += 1
    if added_or_updated:
        events_path.write_text(json.dumps(events, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return added_or_updated


if __name__ == "__main__":
    main()
