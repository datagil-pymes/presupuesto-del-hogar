"""Resumen del año: presupuesto contra real por mes, por categoría y lo que aportó cada uno."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from core import datos, reparto, sesion, ui
from core.estilos import AZUL, MAGENTA
from core.vistas import mes_corto

c = sesion.ctx()
h, nom = c["hogar"], c["nombres"]
gastos, cats = datos.gastos(h), datos.categorias(h)
pcts, pres_mes = datos.del_hogar("Porcentajes", h), datos.del_hogar("Presupuestos", h)

anios = sorted(gastos["fecha"].dt.year.unique(), reverse=True) if not gastos.empty else []
cab, sel = st.columns([3, 1], vertical_alignment="bottom")
with cab:
    ui.encabezado("Resumen del año", "Cómo se comparó cada mes con lo planeado")
if not anios:
    st.info("Todavía no hay gastos registrados.")
    st.stop()
anio = sel.selectbox("Año", anios)
g = gastos[gastos["fecha"].dt.year == anio]
meses = sorted(g["fecha"].dt.strftime("%Y-%m").unique())

filas = []
for m in meses:
    pv = reparto.presupuesto_vs_real(cats, pres_mes, gastos, m)
    filas.append({"mes": mes_corto(m), "Presupuesto": pv["presupuesto"].sum(), "Real": pv["real"].sum()})
t = pd.DataFrame(filas)

k1, k2, k3 = ui.kpis("resumen", 3)
k1.metric("Gastado en el año", ui.pesos(t["Real"].sum()))
k2.metric("Presupuesto de esos meses", ui.pesos(t["Presupuesto"].sum()))
k3.metric("Promedio mensual", ui.pesos(t["Real"].mean()))

izq, der = ui.lados("resumen")
with izq:
    st.markdown("##### Presupuesto contra real")
    fig = go.Figure()
    fig.add_bar(x=t["mes"], y=t["Real"], name="Real", marker_color=MAGENTA)
    fig.add_scatter(x=t["mes"], y=t["Presupuesto"], name="Presupuesto", mode="lines+markers",
                    line=dict(color=AZUL, width=3))
    fig.update_yaxes(tickformat="$,.0f", rangemode="tozero")
    st.plotly_chart(ui.figura(fig, 340), width="stretch")
with der:
    st.markdown("##### Por categoría")
    nombres_cat = cats.set_index("id")["nombre"]
    por_cat = (g.assign(Categoría=g["id_categoria"].map(nombres_cat), mes=g["fecha"].dt.strftime("%Y-%m").map(mes_corto))
               .groupby(["mes", "Categoría"], sort=False)["valor"].sum().reset_index())
    fig = px.bar(por_cat, x="mes", y="valor", color="Categoría", labels={"valor": "", "mes": ""},
                 color_discrete_sequence=ui.SERIES)
    fig.update_yaxes(tickformat="$,.0f")
    st.plotly_chart(ui.figura(fig, 340), width="stretch")

st.markdown("##### Lo que aportó cada uno")
cu = reparto.cuadre(g, cats, pcts, pd.DataFrame(columns=["de", "para", "valor"]), c["correos"])
cols = ui.kpis("aportes", len(cu))
for col, (_, r) in zip(cols, cu.iterrows()):
    col.metric(nom.get(r["correo"], r["correo"]), ui.pesos(r["pago"]),
               help=f"Le tocaba {ui.pesos(r['le_toca'])} según el reparto del año.")
