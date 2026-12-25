import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

APIFY_TOKEN = os.environ["APIFY_TOKEN"]

PAGE_URLS = [
    "https://www.facebook.com/rsvglobalbuenosairesargentina",
    "https://www.facebook.com/rsvglobal.live",
]

GROUP_URLS = [
    "https://www.facebook.com/groups/2907105262864444",
    "https://www.facebook.com/groups/acrr.argentina",
]

OUTPUT_FILE = Path("data/facebook_posts.json")


def run_actor(actor_id: str, payload: dict) -> list[dict]:
    url = f"https://api.apify.com/v2/acts/{actor_id}/run-sync-get-dataset-items?token={APIFY_TOKEN}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read().decode("utf-8"))


NOISE_KEYWORDS = (
    "feliz navidad",
    "felices fiestas",
    "feliz año",
    "feliz ano",
    "feliz dia",
    "feliz día",
    "buen comienzo",
)

RANKING_KEYWORDS = ("ranking", "n°1", "nº1", "1°", "podio", "campeón", "campeon")
RESULT_KEYWORDS = ("resultado", "resultados", "puntaje", "puntuación", "calificación", "exposici", "sieger", "klubsieger", "igp", "bh", "zdp")
ANNOUNCEMENT_KEYWORDS = ("comunicado", "fe de erratas", "reglamento", "asamblea", "inscripci", "fecha", "juez", "figurante")


def extract_images(item: dict) -> list[str]:
    urls: list[str] = []
    for m in item.get("media") or []:
        if isinstance(m, dict):
            u = m.get("thumbnail") or m.get("image") or m.get("url") or (m.get("photo_image") or {}).get("uri")
            if u:
                urls.append(u)
    for a in item.get("attachments") or []:
        if isinstance(a, dict):
            u = a.get("thumbnail") or a.get("image") or (a.get("media") or {}).get("image", {}).get("uri")
            if u:
                urls.append(u)
    # deduplicar manteniendo orden
    return list(dict.fromkeys(urls))


def classify_post(text: str, has_images: bool) -> str | None:
    t = text.lower()
    if any(k in t for k in NOISE_KEYWORDS) and not any(k in t for k in RANKING_KEYWORDS + RESULT_KEYWORDS):
        return None
    if any(k in t for k in RANKING_KEYWORDS):
        return "ranking"
    if any(k in t for k in RESULT_KEYWORDS):
        return "result"
    if any(k in t for k in ANNOUNCEMENT_KEYWORDS):
        return "announcement"
    return "image_pending_ocr" if has_images else None


def normalize_posts(items: list[dict], source_type: str) -> list[dict]:
    results = []
    for item in items:
        text = (item.get("text") or "").strip()
        images = extract_images(item)
        if not text and not images:
            continue
        category = classify_post(text, bool(images))
        if category is None:
            continue
        results.append({
            "source_type": source_type,
            "category": category,
            "source_url": item.get("facebookUrl") or item.get("pageName") or "",
            "post_url": item.get("url") or item.get("topLevelUrl") or "",
            "text": text,
            "images": images,
            "time": item.get("time") or item.get("timestamp") or "",
            "likes": item.get("likes") or item.get("likesCount") or 0,
            "comments": item.get("comments") or item.get("commentsCount") or 0,
        })
    return results


def main() -> None:
    all_posts: list[dict] = []

    if PAGE_URLS:
        raw_pages = run_actor(
            "apify~facebook-posts-scraper",
            {
                "startUrls": [{"url": u} for u in PAGE_URLS],
                "resultsLimit": 5,
            },
        )
        all_posts.extend(normalize_posts(raw_pages, "page"))

    if GROUP_URLS:
        raw_groups = run_actor(
            "apify~facebook-groups-scraper",
            {
                "startUrls": [{"url": u} for u in GROUP_URLS],
                "resultsLimit": 5,
            },
        )
        all_posts.extend(normalize_posts(raw_groups, "group"))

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


if __name__ == "__main__":
    main()
