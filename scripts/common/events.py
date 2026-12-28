import re
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

LEAGUE_COLORS = {
    "POA": "#A8D5BA",
    "RSV2000": "#B8D4E3",
    "WUSV": "#F4C2C2",
    "FCI": "#E6E6FA",
    "FMBB": "#FFDEB4",
    "CBKC": "#FFE5B4",
    "CHILCOA": "#D4E6F1",
    "COAPA": "#E8DAEF",
}


def fetch_text(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    return " ".join(soup.get_text(" ", strip=True).split())


def clean_judges(judges: dict | None) -> dict | None:
    if not judges:
        return None
    cleaned = {}
    for k, v in judges.items():
        if not v:
            continue
        val = str(v).strip()
        if val.lower() in ("a confirmar", "tba", "tbd", "pendiente", "-", "none", "nn"):
            continue
        cleaned[k] = val
    return cleaned if cleaned else None


def merge_judges(ev: dict, new_judges: dict | None) -> bool:
    if not new_judges:
        return False
    merged = dict(ev.get("judges") or {})
    merged.update(new_judges)
    merged = clean_judges(merged)
    if merged and merged != ev.get("judges"):
        ev["judges"] = merged
        return True
    return False


def parse_generic_judges(text: str) -> dict | None:
    if not text:
        return None
    m = re.search(
        r"(?:juez|jueces|ju[ií]z|ju[ií]zes|[aá]rbitro|[aá]rbitros|judge|judges)\s*[:\-]\s*([^\n\r|;]+?)(?=\s+(?:localiza[cç][aã]o|data|fecha|superintendente|modalidades|close|doc-|\d{1,2}\s+de\s+|$))",
        text,
        flags=re.IGNORECASE,
    )
    if not m:
        return None
    raw = m.group(1).strip(" .,-")
    return clean_judges({"head": raw}) if raw else None


def upsert_event_record(existing: dict, incoming: dict) -> tuple[dict, bool]:
    out = dict(existing)
    changed = False
    for k, v in incoming.items():
        if k == "judges":
            if isinstance(v, dict):
                cleaned = clean_judges(v)
                if cleaned:
                    merged = dict(out.get("judges") or {}) if isinstance(out.get("judges"), dict) else {}
                    merged.update(cleaned)
                    merged = clean_judges(merged)
                    if merged and merged != out.get("judges"):
                        out["judges"] = merged
                        changed = True
            elif isinstance(v, list):
                cleaned_list = [str(x).strip() for x in v if str(x).strip()]
                if cleaned_list and cleaned_list != out.get("judges"):
                    out["judges"] = cleaned_list
                    changed = True
        elif v not in (None, "", []):
            if out.get(k) != v:
                out[k] = v
                changed = True
    return out, changed
