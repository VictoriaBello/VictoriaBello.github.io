import json
import os
import re
import urllib.request

_OCR_READER = None


def run_actor(actor_id: str, payload: dict, timeout: int = 300) -> list[dict]:
    token = os.environ["APIFY_TOKEN"]
    url = f"https://api.apify.com/v2/acts/{actor_id}/run-sync-get-dataset-items?token={token}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def sanitize_text_urls(text: str) -> str:
    text = re.sub(r"(https?://\S+?)(\n)", r"\1 \2", text)
    text = re.sub(r"(\n)(https?://)", r"\1 \2", text)
    return text


def _get_ocr_reader():
    global _OCR_READER
    if _OCR_READER is None:
        import easyocr
        _OCR_READER = easyocr.Reader(["es", "en"], gpu=False, verbose=False)
    return _OCR_READER


def run_ocr_on_url(image_url: str, timeout: int = 30) -> str:
    try:
        req = urllib.request.Request(image_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content = resp.read()
        reader = _get_ocr_reader()
        lines = reader.readtext(content, detail=0)
        return " ".join(str(x).strip() for x in lines if str(x).strip())
    except Exception as exc:
        print(f"[WARN] OCR falló para {image_url}: {exc}")
        return ""


def extract_images(item: dict) -> list[str]:
    urls: list[str] = []
    for m in item.get("media") or []:
        if isinstance(m, dict):
            u = (
                m.get("thumbnail")
                or m.get("image")
                or m.get("url")
                or (m.get("photo_image") or {}).get("uri")
            )
            if u:
                urls.append(u)
    for a in item.get("attachments") or []:
        if isinstance(a, dict):
            u = (
                a.get("thumbnail")
                or a.get("image")
                or (a.get("media") or {}).get("image", {}).get("uri")
            )
            if u:
                urls.append(u)
    return list(dict.fromkeys(urls))
