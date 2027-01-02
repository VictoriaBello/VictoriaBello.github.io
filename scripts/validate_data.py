import glob
import json
import math
import re
import sys

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

def check_date(val, label):
    if not val:
        return []
    parts = [p.strip() for p in str(val).split("/")]
    errs = []
    for p in parts:
        if not DATE_RE.match(p):
            errs.append(f"{label}: fecha inválida '{val}'")
    return errs

def collect_keys(obj, prefix=""):
    keys = []
    for k, v in obj.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            keys.extend(collect_keys(v, key))
        else:
            keys.append(key)
    return sorted(keys)

def is_invalid_number(val):
    if isinstance(val, bool):
        return True
    if not isinstance(val, (int, float)):
        return False
    return math.isnan(val) or math.isinf(val) or val < 0

def main():
    errors = []
    warnings = []

    files = sorted(glob.glob("data/*.json"))
    if not files:
        print("ERROR: No se encontraron archivos en data/*.json")
        sys.exit(1)

    loaded = {}
    for path in files:
        try:
            with open(path, "r", encoding="utf-8") as f:
                loaded[path] = json.load(f)
            print(f"OK JSON: {path}")
        except Exception as e:
            errors.append(f"{path}: error de sintaxis JSON -> {e}")

    # Paridad de claves en data/lang.json
    lang_data = loaded.get("data/lang.json")
    if isinstance(lang_data, dict):
        es_keys = collect_keys(lang_data.get("es", {}))
        for code in ("en", "pt"):
            other_keys = collect_keys(lang_data.get(code, {}))
            if other_keys != es_keys:
                missing = sorted(set(es_keys) - set(other_keys))
                extra = sorted(set(other_keys) - set(es_keys))
                errors.append(f"data/lang.json ({code}): claves desalineadas (faltan={missing}, sobran={extra})")

    # Validar fechas e IDs duplicados en news.json, events.json, results_*.json
    RESULT_FILES = (
        "data/results_caniva.json",
        "data/results_poa.json",
        "data/results_cbkc.json",
        "data/results_fci.json",
        "data/results_fmbb.json",
        "data/results_rsv2000.json",
        "data/results_wusv.json",
    )
    ALLOWED_SCOPES = {"national", "latam", "international"}

    for name in ("data/news.json", "data/events.json", *RESULT_FILES):
        data = loaded.get(name)
        if not isinstance(data, list):
            continue
        seen_ids = set()
        for i, item in enumerate(data):
            item_id = item.get("id")
            if item_id:
                if item_id in seen_ids:
                    errors.append(f"{name}[{i}]: id duplicado '{item_id}'")
                seen_ids.add(item_id)

            date_val = item.get("date")
            errors.extend(check_date(date_val, f"{name}[{i}]"))

            start_date = item.get("startDate")
            end_date = item.get("endDate")
            if start_date and end_date:
                errors.extend(check_date(start_date, f"{name}[{i}].startDate"))
                errors.extend(check_date(end_date, f"{name}[{i}].endDate"))
                if DATE_RE.match(str(start_date)) and DATE_RE.match(str(end_date)) and str(start_date) > str(end_date):
                    errors.append(f"{name}[{i}]: startDate ({start_date}) > endDate ({end_date})")

    # Validar scope y puntajes en results_*.json
    for rname in RESULT_FILES:
        results = loaded.get(rname)
        if not isinstance(results, list):
            continue
        for i, item in enumerate(results):
            scope = item.get("scope")
            if scope not in ALLOWED_SCOPES:
                errors.append(f"{rname}[{i}] ({item.get('id', '?')}): scope inválido '{scope}' (permitidos: {sorted(ALLOWED_SCOPES)})")
            if rname == "data/results_poa.json" and scope != "national":
                errors.append(f"{rname}[{i}] ({item.get('id', '?')}): POA debe tener scope='national', tiene '{scope}'")
            if rname == "data/results_cbkc.json" and scope != "latam":
                errors.append(f"{rname}[{i}] ({item.get('id', '?')}): CBKC debe tener scope='latam', tiene '{scope}'")
            podium = item.get("podium") or []
            for p in podium:
                a, b, c, total = p.get("a"), p.get("b"), p.get("c"), p.get("total")
                for field, val in (("a", a), ("b", b), ("c", c), ("total", total)):
                    if is_invalid_number(val):
                        errors.append(f"{rname}[{i}] ({item.get('id', '?')} - {p.get('handler', '?')}): {field} inválido ({val})")
                if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (a, b, c, total)):
                    if a + b + c != total:
                        msg = f"{rname}[{i}] ({item.get('id', '?')} - {p.get('handler', '?')}): {a}+{b}+{c}={a+b+c} != {total}"
                        if p.get("scoreWarning"):
                            warnings.append(f"[conocido] {msg}")
                        else:
                            errors.append(msg)

    for w in warnings:
        print(f"WARN: {w}")

    if errors:
        print("\nERRORES ENCONTRADOS:")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)

    print("\nValidación completada sin errores.")

if __name__ == "__main__":
    main()
