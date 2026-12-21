"""Análisis del resumen: aportes por persona, por categoría y estadísticas del gasto (lógica pura, sin Streamlit).

Todo recibe los gastos YA filtrados al rango de meses elegido (columna `mes` = mes al que corresponde el gasto).
Los valores que reparte la app (lo que le corresponde a cada uno) van redondeados a $50 como en el cuadre.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from core import reparto

DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]


def _num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce").fillna(0).astype(float)


def _participacion(s: pd.Series) -> pd.Series:
    total = s.sum()
    return s / total if total else s * 0.0


# ---------------------------------------------------------------- personas
def aportes_por_persona(gastos: pd.DataFrame, categorias: pd.DataFrame, porcentajes: pd.DataFrame,
                        pagos: pd.DataFrame, correos: list[str]) -> pd.DataFrame:
    """Por miembro: pagó, le correspondía, diferencia, participación (%) en lo pagado y en lo que corresponde,
    pagos entre ustedes y saldo del periodo (+ = le deben)."""
    t = reparto.cuadre(gastos, categorias, porcentajes, pagos, correos)
    t["diferencia"] = t["pago"] - t["le_toca"]
    t["pct_pago"] = _participacion(t["pago"])
    t["pct_toca"] = _participacion(t["le_toca"])
    return t


def persona_categoria(gastos: pd.DataFrame, categorias: pd.DataFrame, porcentajes: pd.DataFrame,
                      correos: list[str]) -> pd.DataFrame:
    """Una fila por categoría y miembro: cuánto pagó y cuánto le correspondía, y su % de la categoría."""
    cols = ["id_categoria", "categoria", "correo", "pago", "le_toca", "pct_toca"]
    if gastos.empty or not correos:
        return pd.DataFrame(columns=cols)
    rep = reparto.repartir(gastos, categorias, porcentajes, correos)
    rep = rep.merge(gastos[["id", "id_categoria"]], on="id", how="left")
    toca = rep.groupby(["id_categoria", "correo"])["le_toca"].sum()
    pago = gastos.groupby(["id_categoria", "pago"])["valor"].sum()
    pago.index = pago.index.set_names(["id_categoria", "correo"])
    ids = sorted(set(gastos["id_categoria"]))
    idx = pd.MultiIndex.from_product([ids, correos], names=["id_categoria", "correo"])
    t = pd.DataFrame({"pago": _num(pago.reindex(idx)), "le_toca": _num(toca.reindex(idx))}).reset_index()
    t["le_toca"] = t["le_toca"].map(reparto.redondear)
    nombres = categorias.set_index("id")["nombre"]
    t["categoria"] = t["id_categoria"].map(nombres).fillna("Sin categoría")
    total_cat = t.groupby("id_categoria")["le_toca"].transform("sum")
    t["pct_toca"] = np.where(total_cat > 0, t["le_toca"] / total_cat.replace(0, 1), 0.0)
    orden = categorias.set_index("id")["orden"]
    t["_o"] = _num(t["id_categoria"].map(orden))
    return t.sort_values(["_o", "categoria", "correo"])[cols].reset_index(drop=True)


def persona_mes(gastos: pd.DataFrame, categorias: pd.DataFrame, porcentajes: pd.DataFrame,
                correos: list[str], meses: list[str]) -> pd.DataFrame:
    """Una fila por mes y miembro: cuánto pagó y cuánto le correspondía."""
    idx = pd.MultiIndex.from_product([meses, correos], names=["mes", "correo"])
    if gastos.empty or not correos:
        return pd.DataFrame({"pago": 0.0, "le_toca": 0.0}, index=idx).reset_index()
    rep = reparto.repartir(gastos, categorias, porcentajes, correos)
    toca = rep.groupby(["mes", "correo"])["le_toca"].sum()
    pago = gastos.groupby(["mes", "pago"])["valor"].sum()
    pago.index = pago.index.set_names(["mes", "correo"])
    t = pd.DataFrame({"pago": _num(pago.reindex(idx)), "le_toca": _num(toca.reindex(idx))}).reset_index()
    t["le_toca"] = t["le_toca"].map(reparto.redondear)
    return t


def detalle_gastos(gastos: pd.DataFrame, categorias: pd.DataFrame, porcentajes: pd.DataFrame,
                   correos: list[str]) -> pd.DataFrame:
    """Auditoría: una fila por gasto con la regla aplicada y, por miembro, su % (pct_<correo>) y su valor
    (valor_<correo>, sin redondear: la suma de las partes es exactamente el valor del gasto)."""
    base = ["id", "fecha", "mes", "concepto", "categoria", "valor", "pago", "regla"]
    if gastos.empty or not correos:
        return pd.DataFrame(columns=base + [f"pct_{k}" for k in correos] + [f"valor_{k}" for k in correos])
    cats = categorias.set_index("id")
    filas = []
    for _, g in gastos.sort_values(["mes", "fecha"]).iterrows():
        mes = reparto.mes_gasto(g)
        if g["id_categoria"] in cats.index:
            cat = cats.loc[g["id_categoria"]]
            tipo, nombre = cat["reparto"], cat["nombre"]
        else:
            cat, tipo, nombre = {"reparto": "porcentaje"}, "porcentaje", "Sin categoría"
        fr = reparto.fracciones(cat, correos, porcentajes, mes)
        if tipo == "porcentaje":
            _, origen = reparto.porcentajes_detalle(porcentajes, correos, mes)
            regla = "% del mes" + ("" if origen == mes else (" (heredado)" if origen else " (sin % guardado: iguales)"))
        else:
            regla = reparto.REPARTOS.get(tipo, tipo)
        fila = {"id": g["id"], "fecha": g["fecha"], "mes": mes, "concepto": g.get("concepto", ""), "categoria": nombre,
                "valor": float(g["valor"]), "pago": g["pago"], "regla": regla}
        for k in correos:
            fila[f"pct_{k}"] = fr.get(k, 0.0)
            fila[f"valor_{k}"] = float(g["valor"]) * fr.get(k, 0.0)
        filas.append(fila)
    return pd.DataFrame(filas)


def participacion_por_regla(gastos: pd.DataFrame, categorias: pd.DataFrame, porcentajes: pd.DataFrame,
                            correos: list[str]) -> dict[str, dict[str, float]]:
    """Por miembro y tipo de reparto, qué % le correspondió: {correo: {'Según % del mes': 0.66, 'Partes iguales': 0.5}}.
    Explica por qué el % de TODO lo gastado es una mezcla y no coincide con el % del mes."""
    det = detalle_gastos(gastos, categorias, porcentajes, correos)
    if det.empty:
        return {k: {} for k in correos}
    tipos = categorias.set_index("nombre")["reparto"].map(lambda t: reparto.REPARTOS.get(t, t))
    det = det.assign(tipo=det["categoria"].map(tipos).fillna(reparto.REPARTOS["porcentaje"]))
    out = {}
    for k in correos:
        por_tipo = det.groupby("tipo")[[f"valor_{k}", "valor"]].sum()
        out[k] = {t: float(r[f"valor_{k}"] / r["valor"]) for t, r in por_tipo.iterrows() if r["valor"]}
    return out


_TEXTO_REGLA = {"Según % del mes": "categorías por % del mes", "Partes iguales": "categorías de partes iguales",
                "Porcentaje fijo": "categorías de % fijo"}


def texto_mezcla(mezcla: dict[str, float]) -> str:
    """{'Según % del mes': 0.66, 'Partes iguales': 0.5} → '66 % en categorías por % del mes · 50 % en ...'"""
    orden = sorted(mezcla.items(), key=lambda kv: list(_TEXTO_REGLA).index(kv[0]) if kv[0] in _TEXTO_REGLA else 9)
    return " · ".join(f"{v * 100:.4g} % en {_TEXTO_REGLA.get(t, t.lower())}" for t, v in orden) or "sin gastos"


# ---------------------------------------------------------------- categorías
def _pendiente(y: pd.Series) -> float:
    """Cambio promedio por mes (regresión lineal). 0 con menos de 2 meses."""
    y = _num(y)
    if len(y) < 2 or y.abs().sum() == 0:
        return 0.0
    return float(np.polyfit(np.arange(len(y)), y.to_numpy(), 1)[0])


def _cv(y: pd.Series) -> float:
    """Coeficiente de variación: desviación / promedio. Mide qué tan estable es un gasto (0 = siempre igual)."""
    y = _num(y)
    m = y.mean()
    return float(y.std(ddof=0) / m) if len(y) and m else float("nan")


def estadisticas_categorias(por_mes: pd.DataFrame, categorias: pd.DataFrame) -> pd.DataFrame:
    """`por_mes`: filas de presupuesto_vs_real de cada mes del rango (columnas id, categoria, presupuesto, real, mes).

    Por categoría: total, % del gasto, presupuesto, % usado, promedio, mínimo, máximo, variabilidad (CV),
    tendencia ($ por mes) y en cuántos meses se pasó del presupuesto.
    """
    cols = ["id", "categoria", "total", "pct_total", "presupuesto", "usado", "promedio", "minimo", "maximo", "cv",
            "tendencia", "meses", "meses_pasados"]
    if por_mes.empty:
        return pd.DataFrame(columns=cols)
    filas = []
    for (cid, nombre), d in por_mes.groupby(["id", "categoria"], sort=False):
        d = d.sort_values("mes")
        real, pres = _num(d["real"]), _num(d["presupuesto"])
        filas.append({"id": cid, "categoria": nombre, "total": real.sum(), "presupuesto": pres.sum(),
                      "promedio": real.mean(), "minimo": real.min(), "maximo": real.max(), "cv": _cv(real),
                      "tendencia": _pendiente(real), "meses": len(d),
                      "meses_pasados": int(((real > pres + reparto.TOLERANCIA) & (pres > 0)).sum())})
    t = pd.DataFrame(filas)
    t["pct_total"] = _participacion(t["total"])
    t["usado"] = np.where(t["presupuesto"] > 0, t["total"] / t["presupuesto"].replace(0, 1), np.nan)
    orden = categorias.set_index("id")["orden"]
    t["_o"] = _num(t["id"].map(orden))
    return t.sort_values(["_o", "categoria"])[cols].reset_index(drop=True)


# ---------------------------------------------------------------- estadísticas del periodo
def meses_activos(resumen: pd.DataFrame) -> pd.DataFrame:
    """Meses con presupuesto o gasto (excluye los meses antes de crear el hogar, que distorsionan promedios)."""
    if resumen.empty:
        return resumen
    return resumen[(_num(resumen["presupuesto"]) > 0) | (_num(resumen["gastado"]) > 0)].reset_index(drop=True)


def estadisticas_mensuales(resumen: pd.DataFrame) -> dict:
    """Sobre `resumen_meses` (solo meses activos): promedio, mediana, desviación, CV, mes más alto y más bajo,
    tendencia, proyección del mes siguiente, cumplimiento del presupuesto y variación mes a mes."""
    r = meses_activos(resumen)
    vacio = {"n": 0, "promedio": 0.0, "mediana": 0.0, "desviacion": 0.0, "cv": float("nan"), "mes_max": None,
             "max": 0.0, "mes_min": None, "min": 0.0, "tendencia": 0.0, "proyeccion": None, "mes_proyeccion": None,
             "dentro": 0, "con_presupuesto": 0, "variaciones": pd.DataFrame(columns=["mes", "variacion"])}
    if r.empty:
        return vacio
    g = _num(r["gastado"])
    pend = _pendiente(g)
    proy, mes_proy = None, None
    if len(r) >= 3:   # con menos de 3 meses una tendencia no dice nada
        a, b = np.polyfit(np.arange(len(g)), g.to_numpy(), 1)
        proy = max(float(a * len(g) + b), 0.0)
        mes_proy = reparto.sumar_meses(r["mes"].iloc[-1], 1)
    con_pres = r[_num(r["presupuesto"]) > 0]
    var = pd.DataFrame({"mes": r["mes"], "variacion": g.pct_change().replace([np.inf, -np.inf], np.nan)}).iloc[1:]
    return {"n": len(r), "promedio": float(g.mean()), "mediana": float(g.median()),
            "desviacion": float(g.std(ddof=0)), "cv": _cv(g),
            "mes_max": r.loc[g.idxmax(), "mes"], "max": float(g.max()),
            "mes_min": r.loc[g.idxmin(), "mes"], "min": float(g.min()),
            "tendencia": pend, "proyeccion": proy, "mes_proyeccion": mes_proy,
            "dentro": int((_num(con_pres["gastado"]) <= _num(con_pres["presupuesto"]) + reparto.TOLERANCIA).sum()),
            "con_presupuesto": len(con_pres), "variaciones": var.reset_index(drop=True)}


def estadisticas_movimientos(gastos: pd.DataFrame) -> dict:
    """Cantidad de gastos, valor promedio y mediano, el más grande y el gasto por día de la semana."""
    dias = pd.DataFrame({"dia": DIAS, "total": 0.0, "cantidad": 0})
    if gastos.empty:
        return {"n": 0, "promedio": 0.0, "mediana": 0.0, "mayor": None, "por_dia": dias}
    v = _num(gastos["valor"])
    mayor = gastos.loc[v.idxmax()]
    por_dia = (gastos.assign(v=v, d=pd.to_datetime(gastos["fecha"]).dt.day_of_week)
               .groupby("d").agg(total=("v", "sum"), cantidad=("v", "size")))
    dias["total"] = _num(dias.index.map(por_dia["total"]))
    dias["cantidad"] = _num(dias.index.map(por_dia["cantidad"])).astype(int)
    return {"n": len(gastos), "promedio": float(v.mean()), "mediana": float(v.median()),
            "mayor": {"concepto": mayor["concepto"], "valor": float(v.max()), "fecha": mayor["fecha"],
                      "id_categoria": mayor["id_categoria"]},
            "por_dia": dias}


# ---------------------------------------------------------------- hallazgos en palabras
def hallazgos(personas: pd.DataFrame, cats_stats: pd.DataFrame, mensual: dict, nombres: dict,
              pesos, nombre_mes) -> list[tuple[str, str]]:
    """Frases cortas con lo más relevante del periodo: [(nivel, texto)], nivel 'ok' | 'alerta' | 'marca'."""
    out = []
    if not cats_stats.empty and cats_stats["total"].sum() > 0:
        top = cats_stats.sort_values("total", ascending=False)
        p = top.iloc[0]
        out.append(("marca", f"{p['categoria']} es el {p['pct_total']:.0%} de todo lo gastado ({pesos(p['total'])})."))
        if len(top) >= 3:
            out.append(("marca", f"Las 3 categorías más grandes suman el {top['pct_total'].head(3).sum():.0%} del gasto."))
        pasadas = cats_stats[cats_stats["meses_pasados"] > 0]
        for _, c in pasadas.sort_values("meses_pasados", ascending=False).head(2).iterrows():
            out.append(("alerta", f"{c['categoria']} se pasó del presupuesto en {c['meses_pasados']} de "
                                  f"{c['meses']} mes(es)."))
        volatil = cats_stats[(cats_stats["meses"] >= 3) & (cats_stats["cv"] > 0.35)]
        if not volatil.empty:
            v = volatil.sort_values("cv", ascending=False).iloc[0]
            out.append(("alerta", f"{v['categoria']} es el gasto menos estable: varía ±{v['cv']:.0%} alrededor de "
                                  f"su promedio de {pesos(v['promedio'])}."))
    if not personas.empty and personas["pago"].sum() > 0 and len(personas) > 1:
        for _, r in personas.iterrows():
            brecha = r["pct_pago"] - r["pct_toca"]
            if abs(brecha) >= 0.05:
                quien = nombres.get(r["correo"], r["correo"])
                out.append(("marca", f"{quien} pagó {pesos(r['pago'])} y le correspondían {pesos(r['le_toca'])}: "
                                     f"{'puso de más' if brecha > 0 else 'puso de menos'} "
                                     f"{pesos(abs(r['diferencia']))}."))
    if mensual.get("n", 0) >= 3:
        t = mensual["tendencia"]
        if abs(t) >= max(0.02 * mensual["promedio"], 1000):
            out.append(("alerta" if t > 0 else "ok",
                        f"El gasto {'sube' if t > 0 else 'baja'} en promedio {pesos(abs(t))} por mes."))
        if mensual["proyeccion"] is not None:
            out.append(("marca", f"Si sigue la tendencia, {nombre_mes(mensual['mes_proyeccion'])} cerraría cerca de "
                                 f"{pesos(reparto.redondear(mensual['proyeccion'], 1000))}."))
    if mensual.get("con_presupuesto", 0):
        d, n = mensual["dentro"], mensual["con_presupuesto"]
        out.append(("ok" if d == n else "alerta", f"Cumplieron el presupuesto en {d} de {n} mes(es)."))
    return out
