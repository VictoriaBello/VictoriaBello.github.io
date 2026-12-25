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


def normalize_posts(items: list[dict], source_type: str) -> list[dict]:
    results = []
    for item in items:
        text = (item.get("text") or "").strip()
        if not text:
            continue
        results.append({
            "source_type": source_type,
            "source_url": item.get("facebookUrl") or item.get("pageName") or "",
            "post_url": item.get("url") or item.get("topLevelUrl") or "",
            "text": text,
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
