import re

from scripts.common.events import fetch_text


def update_cbkc_events(events: list[dict]) -> bool:
    changed = False
    for ev in events:
        if ev.get("league") != "CBKC" or not ev.get("link"):
            continue
        if "cnacbkc.com.br" not in ev["link"]:
            continue
        try:
            text = fetch_text(ev["link"])
            m = re.search(r"Ju[ií]zes:\s*(.+?)\s*(?:Figurantes:|Inscri[cç][õo]es|Valores|Prazo)", text, re.I)
            if not m:
                print(f"[CBKC CHECK] {ev['id']}: sin bloque Juízes.")
                continue
            raw = m.group(1).strip(" .;")
            if "," in raw or ";" in raw:
                names = [n.strip(" .;") for n in re.split(r"[,;]", raw) if n.strip(" .;")]
            else:
                names = [raw]
            if names and ev.get("judges") != names:
                ev["judges"] = names
                changed = True
                print(f"[CBKC JUDGES UPDATED] {ev['id']}: {names}")
        except Exception as exc:
            print(f"[ERR CBKC] {ev['id']}: {exc}")
    return changed
