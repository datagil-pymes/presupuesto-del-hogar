"""Lógica pura del presupuesto del hogar (sin Streamlit ni Sheets): reparto, cuadre y presupuesto.

Tipos de reparto por categoría:
- "porcentaje": según el % de cada miembro en ese mes (hoja Porcentajes; suman 100 %).
- "iguales":    total entre el número de miembros (ej. cuota del Fideicomiso 50 / 50).
- "fijo":       un % por miembro que no cambia, guardado en la categoría: "correo:0.7;correo2:0.3".
"""
from __future__ import annotations

import pandas as pd

REPARTOS = {"porcentaje": "Según % del mes", "iguales": "Partes iguales", "fijo": "Porcentaje fijo"}
# Redondeo a moneda colombiana: la moneda más pequeña en circulación es de $50. Los valores que calcula la app
# (lo que le toca a cada uno, saldos y transferencias) se redondean al múltiplo de $50 más cercano: 142.444 → 142.450.
# Los gastos registrados se muestran tal cual los escribieron.
REDONDEO = 50
TOLERANCIA = REDONDEO / 2  # un saldo menor que medio redondeo se considera saldado


def _num(serie: pd.Series) -> pd.Series:
    """Números (float) sin vacíos. Con pandas 3, mapear una columna de texto con una tabla vacía devuelve texto,
    y luego restar falla; por eso toda columna de plata pasa por aquí."""
    return pd.to_numeric(serie, errors="coerce").fillna(0).astype(float)


def redondear(valor: float, paso: int = REDONDEO) -> float:
    """Al múltiplo de `paso` más cercano; las mitades se alejan del cero (25 → 50, −25 → −50)."""
    if valor is None or valor != valor:
        return 0
    signo = -1 if valor < 0 else 1
    return signo * int(abs(valor) / paso + 0.5) * paso


def redondear_saldos(saldos: pd.Series, paso: int = REDONDEO) -> pd.Series:
    """Redondea saldos que suman cero sin que dejen de sumar cero: la diferencia del redondeo (como mucho
    unos pocos pasos) se le carga al saldo más grande, que es el que menos se nota."""
    r = saldos.map(lambda v: redondear(v, paso)).astype(float)
    sobra = r.sum()
    if abs(sobra) >= paso / 2 and not r.empty:
        r.loc[r.abs().idxmax()] -= redondear(sobra, paso)
    return r


def mes_de(fecha) -> str:
    return pd.Timestamp(fecha).strftime("%Y-%m")


def es_mes(v) -> bool:
    """'2026-12' sí; '', None, 'abc' no."""
    v = str(v or "").strip()
    return len(v) == 7 and v[4] == "-" and v[:4].isdigit() and v[5:].isdigit() and 1 <= int(v[5:]) <= 12


def mes_gasto(g) -> str:
    """Mes al que corresponde un gasto: el elegido al registrarlo o, si no hay, el de la fecha de pago."""
    m = g.get("mes", "") if hasattr(g, "get") else ""
    return str(m).strip() if es_mes(m) else mes_de(g["fecha"])


def meses_de_gastos(gastos: pd.DataFrame) -> pd.Series:
    if gastos.empty:
        return pd.Series(dtype=str)
    if "mes" not in gastos:
        return gastos["fecha"].map(mes_de)
    return gastos.apply(mes_gasto, axis=1)


def sumar_meses(mes: str, n: int) -> str:
    a, m = map(int, mes.split("-"))
    total = a * 12 + (m - 1) + n
    return f"{total // 12:04d}-{total % 12 + 1:02d}"


def rango_meses(desde: str, hasta: str) -> list[str]:
    out, m = [], desde
    while m <= hasta:
        out.append(m)
        m = sumar_meses(m, 1)
    return out


# ---------------------------------------------------------------- vigencia de categorías
def vigente(categoria, mes: str) -> bool:
    """¿La categoría existe en `mes`? Desde su mes de inicio y hasta su mes final (si la desactivaron).

    Categorías antiguas sin 'desde' existen siempre; una inactiva sin 'hasta' (datos viejos) no cuenta.
    """
    desde = str(categoria.get("desde", "") or "").strip()
    hasta = str(categoria.get("hasta", "") or "").strip()
    if es_mes(desde) and mes < desde:
        return False
    if es_mes(hasta):
        return mes <= hasta
    return bool(categoria.get("activa", True))


def categorias_del_mes(categorias: pd.DataFrame, mes: str, gastos: pd.DataFrame | None = None) -> pd.DataFrame:
    """Categorías vigentes en `mes`, más las que tengan gastos ese mes aunque no estén vigentes."""
    if categorias.empty:
        return categorias
    con_gastos = set()
    if gastos is not None and not gastos.empty:
        con_gastos = set(gastos.loc[meses_de_gastos(gastos) == mes, "id_categoria"])
    m = categorias.apply(lambda c: vigente(c, mes) or c["id"] in con_gastos, axis=1)
    return categorias[m].sort_values(["orden", "nombre"]).reset_index(drop=True)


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


def porcentajes_detalle(porcentajes: pd.DataFrame, correos: list[str], mes: str) -> tuple[dict, str | None]:
    """Como porcentajes_mes, pero dice también de qué mes salen: el mismo `mes` si se guardó para ese mes,
    un mes anterior si se heredan, o None si no hay ninguno guardado (partes iguales)."""
    if not correos:
        return {}, None
    p = porcentajes[porcentajes["correo"].isin(correos)] if not porcentajes.empty else porcentajes
    if not p.empty:
        previos = p[p["mes"] <= mes]
        if not previos.empty:
            ultimo = previos["mes"].max()
            fila = previos[previos["mes"] == ultimo].groupby("correo")["porcentaje"].last()
            total = fila.sum()
            if total > 0:
                return {c: float(fila.get(c, 0)) / total for c in correos}, ultimo
    return {c: 1 / len(correos) for c in correos}, None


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
        mes = mes_gasto(g)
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
    tabla["pago"] = _num(tabla["correo"].map(pago))
    tabla["le_toca"] = _num(tabla["correo"].map(toca))
    tabla["envio"] = _num(tabla["correo"].map(env))
    tabla["recibio"] = _num(tabla["correo"].map(rec))
    tabla["saldo"] = tabla["pago"] - tabla["le_toca"] + tabla["envio"] - tabla["recibio"]
    # A pesos colombianos ($50). El saldo se calcula exacto y se redondea al final para que siga sumando cero.
    tabla["le_toca"] = tabla["le_toca"].map(redondear)
    tabla["saldo"] = redondear_saldos(tabla["saldo"])
    return tabla


def simplificar(saldos: dict[str, float]) -> list[tuple[str, str, float]]:
    """Lista mínima de transferencias (deudor, acreedor, valor): cruza al mayor deudor con el mayor acreedor."""
    deben = sorted([[c, -s] for c, s in saldos.items() if s < -TOLERANCIA], key=lambda x: -x[1])
    cobran = sorted([[c, s] for c, s in saldos.items() if s > TOLERANCIA], key=lambda x: -x[1])
    out, i, j = [], 0, 0
    while i < len(deben) and j < len(cobran):
        v = min(deben[i][1], cobran[j][1])
        out.append((deben[i][0], cobran[j][0], redondear(v)))
        deben[i][1] -= v
        cobran[j][1] -= v
        if deben[i][1] <= TOLERANCIA:
            i += 1
        if cobran[j][1] <= TOLERANCIA:
            j += 1
    return out


# ---------------------------------------------------------------- presupuesto
def _alcance(presupuestos: pd.DataFrame) -> pd.Series:
    """Registros viejos (sin 'alcance') eran cambios de un solo mes."""
    if "alcance" not in presupuestos:
        return pd.Series("mes", index=presupuestos.index)
    return presupuestos["alcance"].astype(str).str.strip().replace("", "mes")


def presupuesto_categoria(categoria, presupuestos: pd.DataFrame, mes: str, ignorar_mes: bool = False) -> float:
    """Presupuesto de una categoría en `mes`.

    Orden: cambio de 'solo este mes' > último cambio 'desde' en o antes de `mes` > valor inicial de la categoría.
    Por eso cambiar un mes nunca altera los meses anteriores. Con ignorar_mes=True se omiten los registros de
    ese mismo mes (sirve para saber cuánto valdría sin el cambio).
    """
    valor = float(categoria.get("presupuesto", 0) or 0)
    if presupuestos is None or presupuestos.empty:
        return valor
    p = presupuestos[presupuestos["id_categoria"] == categoria["id"]]
    if p.empty:
        return valor
    alc = _alcance(p)
    if ignorar_mes:
        p, alc = p[p["mes"] != mes], alc[p["mes"] != mes]
    solo = p[(alc == "mes") & (p["mes"] == mes)]
    if not solo.empty:
        return float(solo["valor"].iloc[-1])
    desde = p[(alc == "desde") & (p["mes"] <= mes)]
    if not desde.empty:
        return float(desde.sort_values("mes")["valor"].iloc[-1])
    return valor


def presupuesto_mes(categorias: pd.DataFrame, presupuestos: pd.DataFrame, mes: str) -> pd.Series:
    """Presupuesto de cada categoría vigente en `mes` (Serie indexada por id de categoría)."""
    vig = categorias_del_mes(categorias, mes)
    return pd.Series({c["id"]: presupuesto_categoria(c, presupuestos, mes) for _, c in vig.iterrows()},
                     dtype=float)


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
    g = gastos[meses_de_gastos(gastos) == mes] if not gastos.empty else gastos
    real = g.groupby("id_categoria")["valor"].sum() if not g.empty else pd.Series(dtype=float)
    cats = categorias_del_mes(categorias, mes, gastos)
    t = pd.DataFrame({"id": cats["id"], "categoria": cats["nombre"]})
    t["presupuesto"] = _num(t["id"].map(pres))
    t["real"] = _num(t["id"].map(real))
    t["diferencia"] = t["presupuesto"] - t["real"]
    t["usado"] = t.apply(lambda r: r["real"] / r["presupuesto"] if r["presupuesto"] else float("nan"), axis=1)
    t["estado"] = t["usado"].map(estado)
    return t.reset_index(drop=True)


def resumen_meses(categorias: pd.DataFrame, presupuestos: pd.DataFrame, gastos: pd.DataFrame,
                  meses: list[str]) -> pd.DataFrame:
    """Una fila por mes: presupuesto, gastado, diferencia y % usado."""
    filas = []
    for m in meses:
        pv = presupuesto_vs_real(categorias, presupuestos, gastos, m)
        p, g = pv["presupuesto"].sum(), pv["real"].sum()
        filas.append({"mes": m, "presupuesto": p, "gastado": g, "diferencia": p - g,
                      "usado": g / p if p else float("nan")})
    return pd.DataFrame(filas, columns=["mes", "presupuesto", "gastado", "diferencia", "usado"])
