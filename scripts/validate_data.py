import glob
import json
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

    # Validar fechas en news.json, events.json, results.json
    for name in ("data/news.json", "data/events.json", "data/results.json"):
        data = loaded.get(name)
        if not isinstance(data, list):
            continue
        for i, item in enumerate(data):
            date_val = item.get("date")
            errors.extend(check_date(date_val, f"{name}[{i}]"))

    # Validar puntajes en results.json
    results = loaded.get("data/results.json")
    if isinstance(results, list):
        for i, item in enumerate(results):
            podium = item.get("podium") or []
            for p in podium:
                a, b, c, total = p.get("a"), p.get("b"), p.get("c"), p.get("total")
                if all(isinstance(x, (int, float)) for x in (a, b, c, total)):
                    if a + b + c != total:
                        msg = f"data/results.json[{i}] ({item.get('id', '?')} - {p.get('handler', '?')}): {a}+{b}+{c}={a+b+c} != {total}"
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
