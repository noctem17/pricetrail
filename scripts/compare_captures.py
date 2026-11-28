"""Compara dos capturas de precios y resume qué cambió entre ellas.

Uso (desde la raíz del proyecto):
    python scripts/compare_captures.py capture_2026-11-24_2000.json capture_2026-11-27_2131.json

Lee los JSON de data/captures, compara cada oferta (tienda + EAN) disponible en
ambas fechas, revisa las capturas intermedias para detectar precios que subieron
y luego bajaron, y guarda la tabla completa en data/output.
"""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CAPTURES_DIR = BASE_DIR / "data" / "captures"
OUTPUT_DIR = BASE_DIR / "data" / "output"
INFLATED_GAP = 1.15  # mismo umbral que alerts.inflated_discount_gap_percent


def load_captures() -> list[dict]:
    return [json.loads(path.read_text(encoding="utf-8")) | {"file": path.name}
            for path in sorted(CAPTURES_DIR.glob("capture_*.json"))]


def cop(value: float | None) -> str:
    return "-" if value is None else "$" + f"{value:,.0f}".replace(",", ".")


def main(before_file: str, after_file: str) -> None:
    captures = load_captures()
    by_file = {capture["file"]: capture for capture in captures}
    before, after = by_file[before_file], by_file[after_file]

    history = defaultdict(list)  # (tienda, ean) -> [(fecha, registro)]
    names = {}
    for capture in captures:
        for row in capture["records"]:
            history[(row["store"], row["ean"])].append((capture["captured_at"], row))
            names[row["ean"]] = row["product"]

    rows, missing = [], []
    for (store, ean), records in history.items():
        old = next((r for t, r in records if t == before["captured_at"]), None)
        new = next((r for t, r in records if t == after["captured_at"]), None)
        if old is None:
            continue
        if new is None:
            missing.append(f"{names[ean]} ({store})")
            continue
        if not (old["available"] and new["available"]):
            continue
        between = [r["price"] for t, r in records
                   if before["captured_at"] < t < after["captured_at"] and r["available"]]
        peak = max(between, default=None)
        rows.append({
            "tienda": store,
            "ean": ean,
            "producto": names[ean],
            "precio_antes": old["price"],
            "precio_despues": new["price"],
            "cambio_pct": round((new["price"] / old["price"] - 1) * 100, 1),
            "pico_intermedio": peak if peak and peak > old["price"] * 1.02 and new["price"] < peak else "",
            "antes_anunciado_inicial": old["list_price"] or "",
            "antes_anunciado_final": new["list_price"] or "",
        })
    rows.sort(key=lambda row: row["cambio_pct"])

    max_seen = defaultdict(float)
    for capture in captures:
        if capture["captured_at"] <= after["captured_at"]:
            for row in capture["records"]:
                max_seen[row["ean"]] = max(max_seen[row["ean"]], row["price"])
    inflated = [r for r in after["records"]
                if r["list_price"] and r["list_price"] > r["price"]
                and r["list_price"] >= INFLATED_GAP * max_seen[r["ean"]]]

    down = [r for r in rows if r["cambio_pct"] < -0.5]
    up = [r for r in rows if r["cambio_pct"] > 0.5]
    print(f"Comparación {before['captured_at']} -> {after['captured_at']}")
    print(f"Ofertas disponibles en ambas fechas: {len(rows)}")
    print(f"  Bajaron: {len(down)} · Subieron: {len(up)} · Igual: {len(rows) - len(down) - len(up)}")
    print(f"  Cambio promedio: {sum(r['cambio_pct'] for r in rows) / len(rows):.1f}%")
    print(f"Ofertas con 'antes' inflado en la segunda captura: {len(inflated)} de {len(after['records'])}")
    print("\nMayores bajadas:")
    for r in down[:10]:
        print(f"  {r['cambio_pct']:6.1f}%  {r['producto']} ({r['tienda']}): {cop(r['precio_antes'])} -> {cop(r['precio_despues'])}")
    print("\nSubieron:")
    for r in up:
        print(f"  {r['cambio_pct']:6.1f}%  {r['producto']} ({r['tienda']}): {cop(r['precio_antes'])} -> {cop(r['precio_despues'])}")
    print("\nSubieron entre las dos fechas y luego bajaron:")
    for r in rows:
        if r["pico_intermedio"]:
            print(f"  {r['producto']} ({r['tienda']}): {cop(r['precio_antes'])} -> pico {cop(r['pico_intermedio'])}"
                  f" -> {cop(r['precio_despues'])}, anunciado con 'antes' de {cop(r['antes_anunciado_final'] or None)}")
    print("\nCambió el precio 'antes' anunciado:")
    for r in rows:
        a, b = r["antes_anunciado_inicial"], r["antes_anunciado_final"]
        if a and b and abs(a - b) > 1:
            print(f"  {r['producto']} ({r['tienda']}): 'antes' {cop(a)} -> {cop(b)}, precio {cop(r['precio_antes'])} -> {cop(r['precio_despues'])}")
    print(f"\nNo encontradas en la segunda captura ({len(missing)}):")
    for item in missing:
        print("  ", item)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUTPUT_DIR / f"comparison_{Path(before_file).stem[8:]}_vs_{Path(after_file).stem[8:]}.csv"
    with out.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print("\nTabla completa:", out.relative_to(BASE_DIR))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
