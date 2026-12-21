"""Resumen: un mes o un rango de meses, con análisis por mes, por persona, por categoría y estadísticas."""
from html import escape

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from core import analisis, datos, reparto, sesion, ui
from core.estilos import AZUL, GRIS, MAGENTA
from core.vistas import mes_corto, nombre_mes

c = sesion.ctx()
h, nom = c["hogar"], c["nombres"]
gastos, cats = datos.gastos(h), datos.categorias(h)
pcts, pres, pagos = datos.del_hogar("Porcentajes", h), datos.del_hogar("Presupuestos", h), datos.pagos(h)
hoy = datos.mes_actual()
color_persona = {k: ui.AVATAR_COLORES[i % len(ui.AVATAR_COLORES)] for i, k in enumerate(c["correos"])}
VERDE, ROJO = "#15803D", "#B91C1C"


def _tabla(df: pd.DataFrame, **kw) -> None:
    filas = len(df.data) if hasattr(df, "data") else len(df)   # acepta DataFrame o Styler
    st.dataframe(df, hide_index=True, width="stretch", height=min(36 * (filas + 1) + 4, 560), **kw)


def _pct(v) -> str:
    return "—" if v is None or v != v else f"{v:.0%}"


ui.encabezado("Resumen", "Presupuesto, gasto y aportes de un mes o de un rango de meses")

# ---------------------------------------------------------------- rango de meses
inicios = list(gastos["mes"]) + [m for m in pres["mes"] if reparto.es_mes(m)] + \
          [m for m in cats.get("desde", pd.Series(dtype=str)) if reparto.es_mes(m)]
primero = min(inicios + [hoy])
ultimo = max(list(gastos["mes"]) + [hoy])
todos = reparto.rango_meses(primero, ultimo)          # desde el primer mes con datos (no meses vacíos)
if len(todos) < 2:                                   # el deslizador necesita al menos dos meses
    todos = [reparto.sumar_meses(todos[0], -1)] + todos

atajos = {"Este mes": (hoy, hoy), "Últimos 3 meses": (reparto.sumar_meses(hoy, -2), hoy),
          "Últimos 6 meses": (reparto.sumar_meses(hoy, -5), hoy),
          "Este año": (f"{hoy[:4]}-01", hoy), "Año pasado": (f"{int(hoy[:4]) - 1}-01", f"{int(hoy[:4]) - 1}-12"),
          "Todo": (todos[0], todos[-1])}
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

# ---------------------------------------------------------------- cálculos del periodo
t = reparto.resumen_meses(cats, pres, gastos, meses)
g_rango = gastos[gastos["mes"].isin(meses)]
p_rango = pagos[pagos["fecha"].dt.strftime("%Y-%m").isin(meses)] if not pagos.empty else pagos
por_mes = pd.concat([reparto.presupuesto_vs_real(cats, pres, gastos, m).assign(mes=m) for m in meses],
                    ignore_index=True)
personas = analisis.aportes_por_persona(g_rango, cats, pcts, p_rango, c["correos"])
per_cat = analisis.persona_categoria(g_rango, cats, pcts, c["correos"])
per_mes = analisis.persona_mes(g_rango, cats, pcts, c["correos"], meses)
mezcla = analisis.participacion_por_regla(g_rango, cats, pcts, c["correos"])
cat_st = analisis.estadisticas_categorias(por_mes, cats)
mensual = analisis.estadisticas_mensuales(t)
movs = analisis.estadisticas_movimientos(g_rango)
tp, tg = t["presupuesto"].sum(), t["gastado"].sum()

k1, k2, k3, k4 = ui.kpis("resumen", 4)
k1.metric("Presupuesto", ui.pesos(tp), help=titulo)
k2.metric("Gastado", ui.pesos(tg), help=f"{movs['n']} gastos en {titulo}")
k3.metric("Sobró" if tp >= tg else "Se pasaron por", ui.pesos(abs(tp - tg)),
          help=f"Usaron el {_pct(tg / tp) if tp else '—'} del presupuesto")
k4.metric("Promedio mensual", ui.pesos(mensual["promedio"]),
          help=f"Sobre {mensual['n']} mes(es) con movimiento (no cuenta meses en cero)")

# ---------------------------------------------------------------- lo más importante
notas = analisis.hallazgos(personas, cat_st, mensual, nom, ui.pesos, nombre_mes)
if notas:
    with st.expander("Lo más importante del periodo", icon=":material/lightbulb:", expanded=True):
        cols = st.columns(2)
        for i, (nivel, texto) in enumerate(notas):
            with cols[i % 2]:
                ui.aviso(texto, "", {"alerta": "alerta", "ok": "ok"}.get(nivel, "marca"))

t_mes, t_per, t_cat, t_est = st.tabs(["Mes a mes", "Por persona", "Por categoría", "Estadísticas"])

# ================================================================ MES A MES
with t_mes:
    izq, der = ui.lados("res_mes", (1.1, 1))
    with izq:
        st.markdown("##### Totales de cada mes")
        tabla = pd.DataFrame({"Mes": t["mes"].map(nombre_mes), "Presupuesto": t["presupuesto"].map(ui.pesos),
                              "Gastado": t["gastado"].map(ui.pesos), "Diferencia": t["diferencia"].map(ui.pesos),
                              "% usado": t["usado"] * 100})
        total = pd.DataFrame([{"Mes": "TOTAL", "Presupuesto": ui.pesos(tp), "Gastado": ui.pesos(tg),
                               "Diferencia": ui.pesos(tp - tg), "% usado": tg / tp * 100 if tp else None}])
        tabla = pd.concat([tabla, total], ignore_index=True)
        _tabla(tabla.style.apply(lambda f: ["font-weight: 800; background-color: rgba(14,42,110,.06)"
                                            if f["Mes"] == "TOTAL" else "" for _ in f], axis=1),
               column_config={"Diferencia": st.column_config.TextColumn(help="Positivo: sobró. Negativo: se pasaron."),
                              "% usado": st.column_config.ProgressColumn(format="%.0f %%", min_value=0,
                                                                         max_value=150)})
    with der:
        st.markdown("##### Presupuesto contra gastado")
        fig = go.Figure()
        x = t["mes"].map(mes_corto)
        fig.add_bar(x=x, y=t["gastado"], name="Gastado", marker_color=MAGENTA)
        fig.add_scatter(x=x, y=t["presupuesto"], name="Presupuesto", mode="lines+markers",
                        line=dict(color=AZUL, width=3))
        fig.update_yaxes(tickformat="$,.0f", rangemode="tozero")
        st.plotly_chart(ui.figura(fig, 340), width="stretch")
    st.markdown("##### Gasto de cada categoría por mes")
    st.caption("Más oscuro = más gasto. Sirve para ver qué categoría se movió en qué mes.")
    mapa = por_mes.pivot_table(index="categoria", columns="mes", values="real", aggfunc="sum", fill_value=0,
                               sort=False)
    if mapa.empty or mapa.to_numpy().sum() == 0:
        st.caption("No hay gastos en estos meses.")
    else:
        mapa = mapa[[m for m in meses if m in mapa.columns]]
        fig = go.Figure(go.Heatmap(
            z=mapa.to_numpy(), x=[mes_corto(m) for m in mapa.columns], y=list(mapa.index),
            colorscale=[[0, "#F1F5F9"], [0.5, "#93A8E3"], [1, AZUL]], showscale=False,
            text=[[ui.pesos(v) if v else "" for v in fila] for fila in mapa.to_numpy()], texttemplate="%{text}",
            hovertemplate="%{y} · %{x}<br>%{text}<extra></extra>", xgap=3, ygap=3))
        fig.update_yaxes(autorange="reversed")
        st.plotly_chart(ui.figura(fig, max(220, 52 * len(mapa) + 60)), width="stretch")

# ================================================================ POR PERSONA
with t_per:
    st.caption("**Pagó**: lo que salió de su bolsillo en gastos de la casa. **Le correspondía**: su parte según el "
               "reparto de cada categoría (% del mes, iguales o fijo), redondeada a $50. La **diferencia** es lo "
               "que puso de más (+) o de menos (−) antes de contar los pagos entre ustedes. El cálculo gasto por "
               "gasto está en Cuentas entre nosotros → 'Cómo se calculó'.")
    cols = ui.kpis("personas", max(len(personas), 1))
    for col, (i, r) in zip(cols, personas.iterrows()):
        nombre = nom.get(r["correo"], r["correo"])
        dif = r["diferencia"]
        chip_dif = ui.chip(f"Puso de más {ui.pesos(dif)}", "exito") if dif > reparto.TOLERANCIA else (
            ui.chip(f"Puso de menos {ui.pesos(-dif)}", "peligro") if dif < -reparto.TOLERANCIA else
            ui.chip("Pagó justo lo suyo", "neutro"))
        pagos_txt = []
        if r["envio"]:
            pagos_txt.append(f"le pagó {ui.pesos(r['envio'])} a los demás")
        if r["recibio"]:
            pagos_txt.append(f"recibió {ui.pesos(r['recibio'])}")
        with col, ui.tarjeta(f"persona_res_{i}"):
            st.markdown(
                f"<div class='dg-pers'>"
                f"<div class='dg-fila-persona' style='padding:2px 0'>{ui.avatar(nombre, i)}"
                f"<span class='dg-fila-nombre'>{escape(nombre)}</span>{chip_dif}</div>"
                f"<div class='dg-pers-grid'>"
                f"<div><span>Pagó</span><b>{ui.pesos(r['pago'])}</b><small>{_pct(r['pct_pago'])} de todo lo gastado</small></div>"
                f"<div><span>Le correspondía</span><b>{ui.pesos(r['le_toca'])}</b>"
                f"<small>{_pct(r['pct_toca'])} de todo lo gastado</small></div></div>"
                f"<small class='dg-pers-nota'><b>Su parte por regla:</b> "
                + escape(analisis.texto_mezcla(mezcla.get(r["correo"], {})))
                + "</small>"
                f"<div class='dg-pers-barra'><div style='width:{min(r['pct_pago'], 1) * 100:.1f}%;"
                f"background:{color_persona[r['correo']]}'></div></div>"
                f"<div class='dg-pers-barra dg-pers-barra-toca'><div style='width:{min(r['pct_toca'], 1) * 100:.1f}%'>"
                f"</div></div>"
                f"<small class='dg-pers-nota'>Barra de color: lo que pagó · barra gris: lo que le correspondía"
                + (f" · {escape(', '.join(pagos_txt))}" if pagos_txt else "") + "</small>"
                f"<div class='dg-pers-saldo'>Saldo del periodo: {ui.chip_saldo(r['saldo'])}</div></div>",
                unsafe_allow_html=True)

    izq, der = ui.lados("res_per", (1, 1))
    with izq:
        st.markdown("##### ¿Quién puso la plata y a quién le tocaba?")
        st.caption("% de todo lo gastado en el periodo. Mezcla las categorías por % del mes con las de partes "
                   "iguales, por eso no coincide con el % del mes.")
        filas = []
        for _, r in personas.iterrows():
            n = nom.get(r["correo"], r["correo"])
            filas += [{"Concepto": "Lo que pagó", "Persona": n, "pct": r["pct_pago"], "valor": r["pago"]},
                      {"Concepto": "Lo que le correspondía", "Persona": n, "pct": r["pct_toca"], "valor": r["le_toca"]}]
        dfp = pd.DataFrame(filas)
        if dfp.empty or dfp["valor"].sum() == 0:
            st.caption("No hay gastos en estos meses.")
        else:
            fig = px.bar(dfp, x="pct", y="Concepto", color="Persona", orientation="h", custom_data=["valor"],
                         color_discrete_sequence=[color_persona[k] for k in c["correos"]],
                         text=dfp["pct"].map(lambda v: f"{v:.0%}" if v >= 0.06 else ""))
            fig.update_traces(hovertemplate="%{fullData.name}: %{x:.1%} · $%{customdata[0]:,.0f}<extra></extra>",
                              textposition="inside", insidetextanchor="middle", textfont_color="#FFFFFF")
            fig.update_xaxes(tickformat=".0%", range=[0, 1], title=None)
            fig.update_yaxes(title=None)
            fig.update_layout(barmode="stack", bargap=0.35)
            st.plotly_chart(ui.figura(fig, 250), width="stretch")
    with der:
        st.markdown("##### Lo que pagó cada uno, mes a mes")
        activos_p = per_mes.groupby("mes")[["pago", "le_toca"]].sum().sum(axis=1)
        pm = per_mes[per_mes["mes"].isin(activos_p[activos_p > 0].index)]
        pm = pm.assign(Mes=pm["mes"].map(mes_corto), Persona=pm["correo"].map(lambda k: nom.get(k, k)))
        if pm["pago"].sum() == 0:
            st.caption("No hay gastos en estos meses.")
        else:
            fig = go.Figure()
            for k in c["correos"]:
                d = pm[pm["correo"] == k]
                n = nom.get(k, k)
                fig.add_bar(x=d["Mes"], y=d["pago"], name=f"{n} pagó", marker_color=color_persona[k])
                fig.add_scatter(x=d["Mes"], y=d["le_toca"], name="Le correspondía", mode="markers",
                                marker=dict(symbol="line-ew", size=26, line=dict(width=3, color=GRIS)),
                                legendgroup="toca", showlegend=k == c["correos"][0],
                                hovertemplate=f"Le correspondía a {n}: $%{{y:,.0f}}<extra></extra>")
            fig.update_layout(barmode="group")
            fig.update_yaxes(tickformat="$,.0f", rangemode="tozero")
            st.plotly_chart(ui.figura(fig, 300), width="stretch")
            st.caption("Barras: lo que pagó. Rayita gris: lo que le correspondía ese mes.")

    st.markdown("##### Lo que le correspondía a cada uno por categoría")
    if per_cat.empty:
        st.caption("No hay gastos en estos meses.")
    else:
        filas = []
        for (cid, cat_n), d in per_cat.groupby(["id_categoria", "categoria"], sort=False):
            fila = {"Categoría": cat_n, "Total": ui.pesos(d["le_toca"].sum())}
            for _, r in d.iterrows():
                n = nom.get(r["correo"], r["correo"])
                fila[f"{n}: le correspondía"] = f"{ui.pesos(r['le_toca'])} ({r['pct_toca']:.0%})"
                fila[f"{n}: pagó"] = ui.pesos(r["pago"])
            filas.append(fila)
        _tabla(pd.DataFrame(filas))
        st.caption("Entre paréntesis, el % de esa categoría que le correspondía a cada uno en el periodo.")

# ================================================================ POR CATEGORÍA
with t_cat:
    izq, der = ui.lados("res_cat", (1, 1.1))
    with izq:
        st.markdown("##### ¿En qué se fue la plata?")
        dona = cat_st[cat_st["total"] > 0]
        if dona.empty:
            st.caption("No hay gastos en estos meses.")
        else:
            fig = go.Figure(go.Pie(labels=dona["categoria"], values=dona["total"], hole=0.58, sort=False,
                                   marker=dict(colors=ui.SERIES[:len(dona)] * 3), textinfo="percent",
                                   hovertemplate="%{label}<br>$%{value:,.0f} · %{percent}<extra></extra>"))
            fig.update_layout(annotations=[dict(text=f"<b>{ui.pesos(tg)}</b><br>gastado", showarrow=False,
                                                font=dict(size=14, color=AZUL))])
            st.plotly_chart(ui.figura(fig, 320), width="stretch")
    with der:
        st.markdown("##### Presupuesto contra gastado por categoría")
        for _, r in cat_st.iterrows():
            ui.barra(r["categoria"], r["total"], r["presupuesto"], reparto.estado(r["usado"]))

    st.markdown("##### Estadísticas de cada categoría")
    st.caption("**Variabilidad**: cuánto cambia el gasto de un mes a otro respecto a su promedio (0 % = siempre "
               "igual; más de 35 % = muy cambiante). **Tendencia**: cuánto sube (+) o baja (−) en promedio cada mes.")
    if cat_st.empty:
        st.caption("No hay categorías en estos meses.")
    else:
        flecha = lambda v: "—" if abs(v) < 1000 else (f"▲ {ui.pesos(v)}/mes" if v > 0 else f"▼ {ui.pesos(-v)}/mes")
        tabla = pd.DataFrame({
            "Categoría": cat_st["categoria"], "Gastado": cat_st["total"].map(ui.pesos),
            "% del gasto": cat_st["pct_total"] * 100, "Presupuesto": cat_st["presupuesto"].map(ui.pesos),
            "% usado": cat_st["usado"] * 100, "Promedio/mes": cat_st["promedio"].map(ui.pesos),
            "Mínimo": cat_st["minimo"].map(ui.pesos), "Máximo": cat_st["maximo"].map(ui.pesos),
            "Variabilidad": cat_st["cv"].map(_pct), "Tendencia": cat_st["tendencia"].map(flecha),
            "Meses pasados": cat_st["meses_pasados"].astype(str) + " de " + cat_st["meses"].astype(str)})
        _tabla(tabla, column_config={
            "% del gasto": st.column_config.ProgressColumn(format="%.0f %%", min_value=0, max_value=100),
            "% usado": st.column_config.ProgressColumn(format="%.0f %%", min_value=0, max_value=150)})

# ================================================================ ESTADÍSTICAS
with t_est:
    if mensual["n"] == 0:
        st.info("No hay movimientos en estos meses.")
    else:
        st.markdown("##### El gasto mensual en números")
        e1, e2, e3, e4 = ui.kpis("est1", 4)
        e1.metric("Promedio", ui.pesos(mensual["promedio"]), help="Suma de lo gastado / número de meses.")
        e2.metric("Mediana", ui.pesos(mensual["mediana"]),
                  help="El mes del medio al ordenarlos: no se deja jalar por un mes raro.")
        e3.metric("Desviación", ui.pesos(mensual["desviacion"]),
                  help="Cuánto se aleja, en promedio, cada mes del promedio.")
        e4.metric("Variabilidad", _pct(mensual["cv"]),
                  help="Desviación / promedio. Menos de 15 %: gasto muy estable. Más de 35 %: muy cambiante.")
        e5, e6, e7, e8 = ui.kpis("est2", 4)
        e5.metric(f"Mes más alto: {nombre_mes(mensual['mes_max'])}", ui.pesos(mensual["max"]))
        e6.metric(f"Mes más bajo: {nombre_mes(mensual['mes_min'])}", ui.pesos(mensual["min"]))
        tend = mensual["tendencia"]
        e7.metric("Tendencia por mes", ("▲ " if tend > 0 else "▼ ") + ui.pesos(abs(tend)) if abs(tend) >= 1000
                  else "Estable",
                  help="Pendiente de la línea recta que mejor se ajusta al gasto de cada mes (regresión lineal).")
        e8.metric(f"Proyección {nombre_mes(mensual['mes_proyeccion'])}" if mensual["proyeccion"] is not None
                  else "Proyección", ui.pesos(reparto.redondear(mensual["proyeccion"], 1000))
                  if mensual["proyeccion"] is not None else "—",
                  help="Siguiente punto de la tendencia. Necesita al menos 3 meses con movimiento.")
        st.caption(f"Cumplieron el presupuesto en **{mensual['dentro']} de {mensual['con_presupuesto']}** mes(es). "
                   f"Calculado sobre {mensual['n']} mes(es) con movimiento.")

        izq, der = ui.lados("res_est", (1.2, 1))
        activos = analisis.meses_activos(t)
        with izq:
            st.markdown("##### Gasto mensual, promedio y tendencia")
            x = activos["mes"].map(mes_corto)
            fig = go.Figure()
            fig.add_scatter(x=x, y=activos["gastado"], name="Gastado", mode="lines+markers",
                            line=dict(color=MAGENTA, width=3))
            fig.add_scatter(x=x, y=[mensual["promedio"]] * len(activos), name="Promedio", mode="lines",
                            line=dict(color=GRIS, dash="dot"))
            if len(activos) >= 2:
                import numpy as np
                a_, b_ = np.polyfit(np.arange(len(activos)), activos["gastado"].astype(float).to_numpy(), 1)
                fig.add_scatter(x=x, y=a_ * np.arange(len(activos)) + b_, name="Tendencia", mode="lines",
                                line=dict(color=AZUL, dash="dash"))
            fig.update_yaxes(tickformat="$,.0f", rangemode="tozero")
            st.plotly_chart(ui.figura(fig, 320), width="stretch")
        with der:
            st.markdown("##### Cambio frente al mes anterior")
            v = mensual["variaciones"].dropna()
            if v.empty:
                st.caption("Hace falta más de un mes con movimiento.")
            else:
                fig = go.Figure(go.Bar(x=v["mes"].map(mes_corto), y=v["variacion"],
                                       marker_color=[ROJO if y > 0 else VERDE for y in v["variacion"]],
                                       text=v["variacion"].map(lambda y: f"{y:+.0%}"), textposition="outside",
                                       hovertemplate="%{x}: %{y:+.1%}<extra></extra>"))
                fig.update_yaxes(tickformat="+.1%", zeroline=True, nticks=6)
                st.plotly_chart(ui.figura(fig, 320), width="stretch")
                st.caption("Rojo: gastaron más que el mes anterior. Verde: gastaron menos.")

        st.markdown("##### Los gastos uno a uno")
        m1, m2, m3, m4 = ui.kpis("est3", 4)
        m1.metric("Gastos registrados", movs["n"])
        m2.metric("Valor promedio", ui.pesos(movs["promedio"]))
        m3.metric("Valor mediano", ui.pesos(movs["mediana"]), help="La mitad de los gastos vale menos que esto.")
        if movs["mayor"]:
            mayor = movs["mayor"]
            que = mayor["concepto"] or cats.set_index("id")["nombre"].get(mayor["id_categoria"], "")
            m4.metric(f"El más grande: {que}", ui.pesos(mayor["valor"]),
                      help=f"{que} · {mayor['fecha']:%d/%m/%Y}")
        izq, der = ui.lados("res_mov", (1, 1))
        with izq:
            st.markdown("##### ¿Qué día de la semana se gasta más?")
            d = movs["por_dia"]
            fig = go.Figure(go.Bar(x=d["dia"], y=d["total"], marker_color=AZUL, customdata=d["cantidad"],
                                   hovertemplate="%{x}: $%{y:,.0f} en %{customdata} gasto(s)<extra></extra>"))
            fig.update_yaxes(tickformat="$,.0f")
            st.plotly_chart(ui.figura(fig, 280), width="stretch")
        with der:
            st.markdown("##### ¿De qué tamaño son los gastos?")
            if g_rango.empty:
                st.caption("No hay gastos en estos meses.")
            else:
                rangos = pd.cut(g_rango["valor"].astype(float), bins=[0, 50_000, 200_000, 500_000, 1_000_000,
                                                                       float("inf")],
                                labels=["Hasta $50 mil", "$50–200 mil", "$200–500 mil", "$500 mil–1 M", "Más de 1 M"])
                r = g_rango.assign(rango=rangos).groupby("rango", observed=False)["valor"].agg(["size", "sum"])
                fig = go.Figure(go.Bar(x=r.index.astype(str), y=r["size"], marker_color=MAGENTA, customdata=r["sum"],
                                       hovertemplate="%{x}: %{y} gasto(s) · $%{customdata:,.0f}<extra></extra>"))
                fig.update_yaxes(title=None, dtick=1 if r["size"].max() < 10 else None)
                st.plotly_chart(ui.figura(fig, 280), width="stretch")
                st.caption("Cuántos gastos hay de cada tamaño (pasa el cursor para ver el total en plata).")
