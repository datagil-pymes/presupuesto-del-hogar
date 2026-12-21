"""Resumen: un mes o un rango de meses, con presupuesto y gasto de cada mes, por categoría y por persona."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from core import datos, reparto, sesion, ui
from core.estilos import AZUL, MAGENTA
from core.vistas import mes_corto, nombre_mes

c = sesion.ctx()
h, nom = c["hogar"], c["nombres"]
gastos, cats = datos.gastos(h), datos.categorias(h)
pcts, pres = datos.del_hogar("Porcentajes", h), datos.del_hogar("Presupuestos", h)
hoy = datos.mes_actual()

ui.encabezado("Resumen", "Presupuesto contra gasto de un mes o de un rango de meses")

# ---------------------------------------------------------------- meses disponibles y rango
inicios = list(gastos["mes"]) + [m for m in pres["mes"] if reparto.es_mes(m)] + \
          [m for m in cats.get("desde", pd.Series(dtype=str)) if reparto.es_mes(m)]
primero = min(inicios + [hoy])
ultimo = max(list(gastos["mes"]) + [hoy])
todos = reparto.rango_meses(min(primero, f"{hoy[:4]}-01"), ultimo)

atajos = {"Este mes": (hoy, hoy), "Últimos 3 meses": (reparto.sumar_meses(hoy, -2), hoy),
          "Este año": (f"{hoy[:4]}-01", hoy), "Año pasado": (f"{int(hoy[:4]) - 1}-01", f"{int(hoy[:4]) - 1}-12")}
if (pedido := st.session_state.pop("_res_atajo", None)) in atajos:
    a, b = atajos[pedido]
    a, b = max(a, todos[0]), min(b, todos[-1])
    if a <= b:
        st.session_state["res_rango"] = (a, b)
    else:
        st.toast(f"No hay datos para '{pedido.lower()}'.", icon=":material/info:")
if "res_rango" not in st.session_state or any(m not in todos for m in st.session_state["res_rango"]):
    st.session_state["res_rango"] = (max(f"{hoy[:4]}-01", todos[0]), min(hoy, todos[-1]))

with ui.tarjeta("rango"):
    desde, hasta = st.select_slider("Meses", options=todos, key="res_rango", format_func=nombre_mes)
    elegido = st.pills("Atajos", list(atajos), selection_mode="single", key="res_atajos",
                       label_visibility="collapsed")
    if elegido:
        st.session_state["_res_atajo"] = elegido
        del st.session_state["res_atajos"]
        st.rerun()
meses = reparto.rango_meses(desde, hasta)
titulo = nombre_mes(desde) if desde == hasta else f"{nombre_mes(desde)} – {nombre_mes(hasta)}"

# ---------------------------------------------------------------- totales
t = reparto.resumen_meses(cats, pres, gastos, meses)
tp, tg = t["presupuesto"].sum(), t["gastado"].sum()
k1, k2, k3, k4 = ui.kpis("resumen", 4)
k1.metric("Presupuesto", ui.pesos(tp), help=titulo)
k2.metric("Gastado", ui.pesos(tg), help=titulo)
k3.metric("Sobró" if tp >= tg else "Se pasaron por", ui.pesos(abs(tp - tg)))
k4.metric("Promedio mensual gastado" if len(meses) > 1 else "Usado del presupuesto",
          ui.pesos(tg / len(meses)) if len(meses) > 1 else (f"{tg / tp:.0%}" if tp else "—"))

# ---------------------------------------------------------------- mes a mes
izq, der = ui.lados("resumen", (1.1, 1))
with izq:
    st.markdown("##### Mes a mes")
    # Pesos como texto con formato colombiano ($1.234.567): el formato numérico de la tabla depende del idioma
    # del navegador y mostraba comas.
    tabla = pd.DataFrame({"Mes": t["mes"].map(nombre_mes), "Presupuesto": t["presupuesto"].map(ui.pesos),
                          "Gastado": t["gastado"].map(ui.pesos), "Diferencia": t["diferencia"].map(ui.pesos),
                          "% usado": t["usado"] * 100})
    total = pd.DataFrame([{"Mes": "TOTAL", "Presupuesto": ui.pesos(tp), "Gastado": ui.pesos(tg),
                           "Diferencia": ui.pesos(tp - tg), "% usado": tg / tp * 100 if tp else None}])
    tabla = pd.concat([tabla, total], ignore_index=True)
    st.dataframe(
        tabla.style.apply(lambda f: ["font-weight: 800; background-color: rgba(14,42,110,.06)"
                                     if f["Mes"] == "TOTAL" else "" for _ in f], axis=1),
        hide_index=True, width="stretch", height=min(36 * (len(tabla) + 1) + 4, 520),
        column_config={
            "Diferencia": st.column_config.TextColumn(help="Positivo: sobró. Negativo: se pasaron."),
            "% usado": st.column_config.ProgressColumn(format="%.0f %%", min_value=0, max_value=150)})
with der:
    st.markdown("##### Presupuesto contra gastado")
    fig = go.Figure()
    x = t["mes"].map(mes_corto)
    fig.add_bar(x=x, y=t["gastado"], name="Gastado", marker_color=MAGENTA)
    fig.add_scatter(x=x, y=t["presupuesto"], name="Presupuesto", mode="lines+markers",
                    line=dict(color=AZUL, width=3))
    fig.update_yaxes(tickformat="$,.0f", rangemode="tozero")
    st.plotly_chart(ui.figura(fig, 330), width="stretch")

# ---------------------------------------------------------------- por categoría
filas = []
for m in meses:
    pv = reparto.presupuesto_vs_real(cats, pres, gastos, m)
    filas.append(pv.assign(mes=m))
pc = pd.concat(filas, ignore_index=True) if filas else pd.DataFrame(columns=["id", "categoria", "presupuesto", "real", "mes"])

izq, der = ui.lados("resumen_cat", (1.1, 1))
with izq:
    st.markdown("##### Por categoría")
    orden = cats.set_index("id")["orden"]
    cat_t = (pc.groupby(["id", "categoria"], as_index=False)[["presupuesto", "real"]].sum()
             .assign(o=lambda d: d["id"].map(orden)).sort_values("o"))
    for _, r in cat_t.iterrows():
        u = r["real"] / r["presupuesto"] if r["presupuesto"] else float("nan")
        ui.barra(r["categoria"], r["real"], r["presupuesto"], reparto.estado(u))
with der:
    st.markdown("##### Gastado por categoría")
    datos_cat = pc[pc["real"] > 0].assign(Mes=lambda d: d["mes"].map(mes_corto))
    if datos_cat.empty:
        st.caption("No hay gastos en estos meses.")
    else:
        fig = px.bar(datos_cat, x="Mes", y="real", color="categoria", labels={"real": "", "Mes": "", "categoria": ""},
                     color_discrete_sequence=ui.SERIES, category_orders={"Mes": list(x)})
        fig.update_yaxes(tickformat="$,.0f")
        st.plotly_chart(ui.figura(fig, 330), width="stretch")

# ---------------------------------------------------------------- por persona
st.markdown("##### Lo que aportó cada uno")
g_rango = gastos[gastos["mes"].isin(meses)]
cu = reparto.cuadre(g_rango, cats, pcts, pd.DataFrame(columns=["de", "para", "valor"]), c["correos"])
cols = ui.kpis("aportes", len(cu))
for col, (_, r) in zip(cols, cu.iterrows()):
    col.metric(nom.get(r["correo"], r["correo"]), ui.pesos(r["pago"]),
               help=f"Pagó {ui.pesos(r['pago'])}; le tocaba {ui.pesos(r['le_toca'])} según el reparto de esos meses.")
