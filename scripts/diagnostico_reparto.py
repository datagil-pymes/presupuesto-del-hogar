"""Diagnóstico del reparto con los datos REALES del Sheet (solo lectura; no escribe nada).

Uso, en la carpeta del proyecto y con el venv activo:
    python scripts/diagnostico_reparto.py            (todos los meses)
    python scripts/diagnostico_reparto.py 2026-12    (solo ese mes)

Lee .streamlit/secrets.toml para conectarse, pero NO imprime ninguna llave ni el ID del Sheet: solo
miembros, porcentajes guardados, categorías y el cálculo de cada gasto.
"""
from __future__ import annotations

import sys
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import pandas as pd  # noqa: E402

from core import analisis, datos, reparto, sheets  # noqa: E402


def pesos(v):
    return ("-" if v < 0 else "") + f"${abs(v):,.0f}".replace(",", ".")


def main():
    sec = tomllib.loads((RAIZ / ".streamlit" / "secrets.toml").read_text(encoding="utf-8"))
    hoja = sheets.Sheet(sec["sheet"]["id"], dict(sec["gcp_service_account"]))
    sheets.base = lambda: hoja                       # sin Streamlit: lectura directa, sin caché
    sheets.leer = lambda t: hoja.leer(t)
    sheets.tocar = lambda: None
    solo_mes = sys.argv[1] if len(sys.argv) > 1 else None
    print(f"pandas {pd.__version__}\n")

    for _, hog in sheets.leer("Hogares").iterrows():
        h = hog["id"]
        print("=" * 100)
        print(f"HOGAR: {hog['nombre']}  (creado {hog['creado_en']})")
        m = datos.miembros(h)
        print("\nMIEMBROS (los que entran en 'partes iguales'):")
        for _, r in m.iterrows():
            print(f"  - {r['nombre'] or '(sin nombre)':<20} {r['correo']:<35} rol={r['rol']:<8} estado={r['estado']}")
        correos = list(datos.nombres(h))
        pcts = datos.del_hogar("Porcentajes", h)
        print("\nPORCENTAJES GUARDADOS (hoja Porcentajes):")
        if pcts.empty:
            print("  (ninguno: todos los meses van en partes iguales)")
        for mes_p, d in pcts.sort_values("mes").groupby("mes"):
            print(f"  {mes_p!r}: " + ", ".join(f"{r['correo']}={r['porcentaje']!r}" for _, r in d.iterrows())
                  + f"   suma={d['porcentaje'].sum():g}")
        cats = datos.categorias(h)
        print("\nCATEGORÍAS:")
        for _, r in cats.iterrows():
            print(f"  - {r['nombre']:<34} reparto={r['reparto']!r:<14} fijos={r['fijos']!r} desde={r['desde']!r} "
                  f"hasta={r['hasta']!r} activa={r['activa']}")

        g = datos.gastos(h)
        if solo_mes:
            g = g[g["mes"] == solo_mes]
        print(f"\nGASTOS: {len(g)}" + (f" (mes {solo_mes})" if solo_mes else ""))
        det = analisis.detalle_gastos(g, cats, pcts, correos)
        for mes_g, d in det.groupby("mes", sort=True):
            vig, origen = reparto.porcentajes_detalle(pcts, correos, mes_g)
            print(f"\n  --- {mes_g}  |  % del mes: " + ", ".join(f"{k.split('@')[0]} {v * 100:g}%" for k, v in vig.items())
                  + f"  ({'guardado en ' + origen if origen else 'partes iguales: no hay % guardado'})")
            for _, r in d.iterrows():
                partes = "  ".join(f"{k.split('@')[0]}: {r[f'pct_{k}'] * 100:5.1f}% = {pesos(r[f'valor_{k}']):>12}"
                                   for k in correos)
                print(f"  {r['fecha']:%Y-%m-%d} {str(r['concepto'])[:22]:<22} {r['categoria'][:24]:<24} "
                      f"{pesos(r['valor']):>12}  [{r['regla']}]  {partes}")
            tot = {k: d[f"valor_{k}"].sum() for k in correos}
            total = d["valor"].sum()
            print("  TOTAL DEL MES " + pesos(total) + "  →  " + "  ".join(
                f"{k.split('@')[0]}: {pesos(v)} ({v / total:.1%} de todo)" for k, v in tot.items()) if total else "")
        print()
        cu = reparto.cuadre(g, cats, pcts, datos.pagos(h) if not solo_mes else pd.DataFrame(columns=["de", "para", "valor"]),
                            correos)
        print("CUADRE" + (" (sin pagos entre ustedes)" if solo_mes else " (acumulado, con pagos entre ustedes)") + ":")
        for _, r in cu.iterrows():
            print(f"  {r['correo']:<35} pagó {pesos(r['pago']):>13}  le tocaba {pesos(r['le_toca']):>13}  "
                  f"saldo {pesos(r['saldo']):>13}")


if __name__ == "__main__":
    main()
