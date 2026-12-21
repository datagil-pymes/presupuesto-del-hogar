"""Lógica pura del presupuesto del hogar (sin Streamlit ni Sheets): reparto, cuadre y presupuesto.

Tipos de reparto por categoría:
- "porcentaje": según el % de cada miembro en ese mes (hoja Porcentajes; suman 100 %).
- "iguales":    total entre el número de miembros (ej. cuota del Fideicomiso 50 / 50).
- "fijo":       un % por miembro que no cambia, guardado en la categoría: "correo:0.7;correo2:0.3".
"""
from __future__ import annotations

import pandas as pd

REPARTOS = {"porcentaje": "Según % del mes", "iguales": "Partes iguales", "fijo": "Porcentaje fijo"}
TOLERANCIA = 1  # pesos


def mes_de(fecha) -> str:
    return pd.Timestamp(fecha).strftime("%Y-%m")


# ---------------------------------------------------------------- porcentajes
def porcentajes_mes(porcentajes: pd.DataFrame, correos: list[str], mes: str) -> dict[str, float]:
    """% de cada miembro en `mes` (fracciones que suman 1). Si ese mes no tiene, usa el último mes
    anterior que tenga; si no hay ninguno, partes iguales. Miembros sin % quedan en 0."""
    if not correos:
        return {}
    p = porcentajes[porcentajes["correo"].isin(correos)] if not porcentajes.empty else porcentajes
    if not p.empty:
        previos = p[p["mes"] <= mes]
        if not previos.empty:
            ultimo = previos["mes"].max()
            fila = previos[previos["mes"] == ultimo].groupby("correo")["porcentaje"].last()
            total = fila.sum()
            if total > 0:
                return {c: float(fila.get(c, 0)) / total for c in correos}
    return {c: 1 / len(correos) for c in correos}


def leer_fijos(texto: str, correos: list[str]) -> dict[str, float]:
    partes = {}
    for trozo in str(texto or "").split(";"):
        if ":" in trozo:
            c, v = trozo.rsplit(":", 1)
            try:
                partes[c.strip().lower()] = float(v.replace(",", "."))
            except ValueError:
                pass
    partes = {c: partes.get(c, 0.0) for c in correos}
    total = sum(partes.values())
    return {c: v / total for c, v in partes.items()} if total > 0 else {c: 1 / len(correos) for c in correos}


def escribir_fijos(partes: dict[str, float]) -> str:
    return ";".join(f"{c}:{round(v, 4)}" for c, v in partes.items())


def fracciones(categoria: pd.Series | dict, correos: list[str], porcentajes: pd.DataFrame, mes: str) -> dict:
    reparto = (categoria or {}).get("reparto", "porcentaje") if isinstance(categoria, dict) else categoria["reparto"]
    if reparto == "iguales":
        return {c: 1 / len(correos) for c in correos}
    if reparto == "fijo":
        return leer_fijos(categoria["fijos"], correos)
    return porcentajes_mes(porcentajes, correos, mes)


# ---------------------------------------------------------------- reparto de gastos
def repartir(gastos: pd.DataFrame, categorias: pd.DataFrame, porcentajes: pd.DataFrame,
             correos: list[str]) -> pd.DataFrame:
    """Una fila por gasto y miembro: cuánto le toca a cada uno."""
    if gastos.empty or not correos:
        return pd.DataFrame(columns=["id", "correo", "le_toca", "mes"])
    cats = categorias.set_index("id")
    filas = []
    for _, g in gastos.iterrows():
        mes = mes_de(g["fecha"])
        cat = cats.loc[g["id_categoria"]] if g["id_categoria"] in cats.index else {"reparto": "porcentaje"}
        for c, f in fracciones(cat, correos, porcentajes, mes).items():
            filas.append({"id": g["id"], "correo": c, "le_toca": g["valor"] * f, "mes": mes})
    return pd.DataFrame(filas)


def cuadre(gastos: pd.DataFrame, categorias: pd.DataFrame, porcentajes: pd.DataFrame, pagos: pd.DataFrame,
           correos: list[str]) -> pd.DataFrame:
    """Por miembro: pagó, le tocaba, pagos enviados/recibidos y saldo (+ = le deben, − = debe)."""
    reparto = repartir(gastos, categorias, porcentajes, correos)
    tabla = pd.DataFrame({"correo": correos})
    pago = gastos.groupby("pago")["valor"].sum() if not gastos.empty else pd.Series(dtype=float)
    toca = reparto.groupby("correo")["le_toca"].sum() if not reparto.empty else pd.Series(dtype=float)
    env = pagos.groupby("de")["valor"].sum() if not pagos.empty else pd.Series(dtype=float)
    rec = pagos.groupby("para")["valor"].sum() if not pagos.empty else pd.Series(dtype=float)
    tabla["pago"] = tabla["correo"].map(pago).fillna(0)
    tabla["le_toca"] = tabla["correo"].map(toca).fillna(0)
    tabla["envio"] = tabla["correo"].map(env).fillna(0)
    tabla["recibio"] = tabla["correo"].map(rec).fillna(0)
    tabla["saldo"] = tabla["pago"] - tabla["le_toca"] + tabla["envio"] - tabla["recibio"]
    return tabla


def simplificar(saldos: dict[str, float]) -> list[tuple[str, str, float]]:
    """Lista mínima de transferencias (deudor, acreedor, valor): cruza al mayor deudor con el mayor acreedor."""
    deben = sorted([[c, -s] for c, s in saldos.items() if s < -TOLERANCIA], key=lambda x: -x[1])
    cobran = sorted([[c, s] for c, s in saldos.items() if s > TOLERANCIA], key=lambda x: -x[1])
    out, i, j = [], 0, 0
    while i < len(deben) and j < len(cobran):
        v = min(deben[i][1], cobran[j][1])
        out.append((deben[i][0], cobran[j][0], round(v)))
        deben[i][1] -= v
        cobran[j][1] -= v
        if deben[i][1] <= TOLERANCIA:
            i += 1
        if cobran[j][1] <= TOLERANCIA:
            j += 1
    return out


# ---------------------------------------------------------------- presupuesto
def presupuesto_mes(categorias: pd.DataFrame, presupuestos: pd.DataFrame, mes: str) -> pd.Series:
    """Presupuesto de cada categoría activa en `mes`: el de ese mes si se cambió, si no el de la categoría."""
    activas = categorias[categorias["activa"]]
    base = activas.set_index("id")["presupuesto"]
    if not presupuestos.empty:
        cambios = presupuestos[presupuestos["mes"] == mes].groupby("id_categoria")["valor"].last()
        base = base.where(~base.index.isin(cambios.index), cambios.reindex(base.index))
    return base


def estado(usado: float) -> str:
    if usado != usado:   # NaN: sin presupuesto
        return ""
    if usado > 1.005:
        return "Pasado"
    if usado >= 0.995:
        return "Completo"
    return "Cuidado" if usado >= 0.8 else "Bien"


def presupuesto_vs_real(categorias: pd.DataFrame, presupuestos: pd.DataFrame, gastos: pd.DataFrame,
                        mes: str) -> pd.DataFrame:
    pres = presupuesto_mes(categorias, presupuestos, mes)
    g = gastos[gastos["fecha"].map(mes_de) == mes] if not gastos.empty else gastos
    real = g.groupby("id_categoria")["valor"].sum() if not g.empty else pd.Series(dtype=float)
    cats = categorias[categorias["activa"]].sort_values(["orden", "nombre"])
    t = pd.DataFrame({"id": cats["id"], "categoria": cats["nombre"]})
    t["presupuesto"] = t["id"].map(pres).fillna(0)
    t["real"] = t["id"].map(real).fillna(0)
    t["diferencia"] = t["presupuesto"] - t["real"]
    t["usado"] = t.apply(lambda r: r["real"] / r["presupuesto"] if r["presupuesto"] else float("nan"), axis=1)
    t["estado"] = t["usado"].map(estado)
    return t.reset_index(drop=True)
