"""Presupuesto del mes: cómo va cada categoría, el % de cada uno y el presupuesto de ese mes."""
import pandas as pd
import streamlit as st

from core import datos, reparto, sesion, ui
from core.vistas import nombre_mes, selector_mes

c = sesion.ctx()
h, nom = c["hogar"], c["nombres"]
gastos, cats = datos.gastos(h), datos.categorias(h)
pcts, pres_mes = datos.del_hogar("Porcentajes", h), datos.del_hogar("Presupuestos", h)

cab, sel = st.columns([3, 1], vertical_alignment="bottom")
with cab:
    ui.encabezado("Presupuesto del mes", "Lo planeado contra lo gastado, y cuánto aporta cada uno")
mes = selector_mes(gastos, "mes_pres", sel)
pv = reparto.presupuesto_vs_real(cats, pres_mes, gastos, mes)


# ---------------------------------------------------------------- % de cada uno
def _chips_pct(partes: dict) -> str:
    return "".join(ui.chip(f"{nom.get(k, k)} {v * 100:g} %", "marca") for k, v in partes.items())


def _origen(m: str, origen: str | None) -> str:
    if origen is None:
        return "Partes iguales (no hay ningún % guardado antes)"
    return "Guardado para este mes" if origen == m else f"Heredado de {nombre_mes(origen)}"


def _editor_pct(m: str, k: str, alcance_fijo: str | None = None) -> None:
    """Campos por persona con la suma en vivo, alcance y guardar. Sin st.form para que la suma reaccione."""
    actual, _ = reparto.porcentajes_detalle(pcts, c["correos"], m)
    cols = st.columns(len(c["correos"]))
    nuevos = {}
    for col, correo in zip(cols, c["correos"]):
        nuevos[correo] = col.number_input(f"{nom.get(correo, correo)} (%)", 0.0, 100.0,
                                          round(actual[correo] * 100, 2), 1.0, format="%g", key=f"pct_{k}_{m}_{correo}")
    suma = sum(nuevos.values())
    ok = abs(suma - 100) <= 0.01
    st.markdown(ui.chip("Suman 100 %", "exito") if ok else ui.chip(f"Suman {suma:g} %: deben sumar 100 %", "peligro"),
                unsafe_allow_html=True)
    posteriores = sorted(m2 for m2 in pcts["mes"].unique() if m2 > m)
    alcance = alcance_fijo or st.segmented_control(
        "Aplicar a", ["desde", "mes"], default="desde", key=f"pct_alc_{k}_{m}", width="stretch",
        format_func=lambda a: f"{nombre_mes(m)} y los siguientes" if a == "desde" else f"Solo {nombre_mes(m)}") \
        or "desde"
    if alcance == "desde" and posteriores:
        st.caption("Reemplaza también los % guardados en: " + ", ".join(nombre_mes(x) for x in posteriores) + ".")
    elif alcance == "mes":
        st.caption(f"{nombre_mes(reparto.sumar_meses(m, 1))} en adelante conserva el % que traía.")
    if st.button("Guardar porcentajes", type="primary", icon=":material/check:", width="stretch", disabled=not ok,
                 key=f"pct_ok_{k}_{m}"):
        try:
            datos.guardar_porcentajes(h, c["correo"], m, nuevos, alcance)
            st.session_state["_aviso_pct"] = f"Porcentajes guardados para {nombre_mes(m)}" + (
                " en adelante" if alcance == "desde" else "")
            st.rerun()
        except (ValueError, datos.SinPermiso) as e:
            st.error(str(e))


@st.dialog("Editar porcentajes")
def _dialogo_editar(m: str) -> None:
    st.markdown(f"**{nombre_mes(m)}**")
    _editor_pct(m, "dlg")


@st.dialog("¿Borrar estos porcentajes?")
def _dialogo_borrar(m: str) -> None:
    partes, _ = reparto.porcentajes_detalle(pcts, c["correos"], m)
    antes, origen = reparto.porcentajes_detalle(pcts[pcts["mes"] != m], c["correos"], m)
    st.markdown(f"**{nombre_mes(m)}**: {_chips_pct(partes)}", unsafe_allow_html=True)
    st.caption(f"Si lo borras, {nombre_mes(m)} usará: {_origen(m, origen).lower()} "
               f"({', '.join(f'{nom.get(k, k)} {v * 100:g} %' for k, v in antes.items())}). "
               "Cambian las cuentas de los gastos de ese mes.")
    a, b = st.columns(2)
    if a.button("Cancelar", width="stretch", key=f"bp_no_{m}"):
        st.rerun()
    with b, st.container(key=f"danger_pct_{m}"):
        if st.button("Sí, borrar", type="primary", icon=":material/delete:", width="stretch", key=f"bp_si_{m}"):
            datos.eliminar_porcentajes(h, c["correo"], m)
            st.session_state["_aviso_pct"] = f"Se borraron los % de {nombre_mes(m)}"
            st.rerun()


def _seccion_porcentajes(m: str) -> None:
    if aviso := st.session_state.pop("_aviso_pct", None):
        st.toast(aviso, icon=":material/check_circle:")
    vigente, origen = reparto.porcentajes_detalle(pcts, c["correos"], m)
    st.caption("Se usan en las categorías 'Según el % del mes'. Un % guardado vale para ese mes y los siguientes "
               "hasta el próximo mes que tenga otro guardado. Los meses anteriores nunca cambian.")

    izq, der = ui.lados("pct", (1, 1.1))
    with izq:
        with ui.tarjeta("pct_vigente"):
            st.markdown(f"<div class='dg-cat'><div class='dg-cat-nombre'>Vigente en {nombre_mes(m)}</div>"
                        f"<div class='dg-fila-chips'>{_chips_pct(vigente)}</div>"
                        f"<small class='dg-pers-nota'>{_origen(m, origen)}</small></div>", unsafe_allow_html=True)
        del_mes = reparto.categorias_del_mes(cats, m, gastos)
        for _, r in del_mes[del_mes["reparto"] != "porcentaje"].iterrows():
            f = reparto.fracciones(r, c["correos"], pcts, m)
            st.caption(f"{r['nombre']}: {reparto.REPARTOS[r['reparto']].lower()} — "
                       + ", ".join(f"{nom.get(k, k)} {v * 100:.0f} %" for k, v in f.items()))
    with der:
        with ui.tarjeta("pct_editar"):
            st.markdown(f"##### Cambiar el % de {nombre_mes(m)}")
            _editor_pct(m, "tab")

    # ---- historial de lo guardado
    st.markdown("##### Porcentajes guardados")
    guardados = sorted(pcts["mes"].unique(), reverse=True) if not pcts.empty else []
    if not guardados:
        st.info("Todavía no hay porcentajes guardados: todos los meses usan partes iguales.")
    for g_mes in guardados:
        partes, _ = reparto.porcentajes_detalle(pcts, c["correos"], g_mes)
        siguiente = next((x for x in sorted(guardados) if x > g_mes), None)
        vigencia = (f"Vale para {nombre_mes(g_mes)}" if siguiente == reparto.sumar_meses(g_mes, 1) else
                    f"Vale de {nombre_mes(g_mes)} a {nombre_mes(reparto.sumar_meses(siguiente, -1))}") if siguiente \
            else f"Vale desde {nombre_mes(g_mes)} en adelante"
        with ui.tarjeta(f"pctg_{g_mes}"):
            info, botones = st.columns([3, 1.4], vertical_alignment="center")
            info.markdown(f"<div class='dg-cat'><div class='dg-cat-nombre'>{nombre_mes(g_mes)}</div>"
                          f"<div class='dg-fila-chips'>{_chips_pct(partes)}"
                          f"{ui.chip(vigencia, 'neutro')}</div></div>", unsafe_allow_html=True)
            with botones, st.container(horizontal=True, horizontal_alignment="right", gap="small"):
                if st.button("Editar", icon=":material/edit:", key=f"pe_{g_mes}"):
                    _dialogo_editar(g_mes)
                with st.container(key=f"danger_pdel_{g_mes}"):
                    if st.button("", icon=":material/delete:", key=f"pd_{g_mes}", help="Borrar"):
                        _dialogo_borrar(g_mes)

    # ---- mes a mes
    st.markdown("##### % de cada uno, mes a mes")
    inicio = min([x for x in list(gastos["mes"]) + guardados if reparto.es_mes(x)] + [m])
    fin = max(list(gastos["mes"]) + guardados + [m, datos.mes_actual()])
    filas = []
    for x in reversed(reparto.rango_meses(inicio, fin)):
        partes, o = reparto.porcentajes_detalle(pcts, c["correos"], x)
        fila = {"Mes": nombre_mes(x)}
        fila.update({nom.get(k, k): f"{v * 100:g} %" for k, v in partes.items()})
        fila["De dónde sale"] = _origen(x, o)
        filas.append(fila)
    tabla = pd.DataFrame(filas)
    st.dataframe(tabla.style.apply(lambda f: ["font-weight: 800" if f["De dónde sale"] == "Guardado para este mes"
                                              else "" for _ in f], axis=1),
                 hide_index=True, width="stretch", height=min(36 * (len(tabla) + 1) + 4, 460))
    st.caption("En negrita, los meses que tienen su propio % guardado; los demás lo heredan.")


t_va, t_pct, t_pres = st.tabs(["Cómo vamos", "% de cada uno", "Presupuesto de este mes"])

with t_va:
    k1, k2, k3 = ui.kpis("presupuesto", 3)
    k1.metric("Presupuesto", ui.pesos(pv["presupuesto"].sum()))
    k2.metric("Gastado", ui.pesos(pv["real"].sum()))
    k3.metric("Disponible", ui.pesos(pv["diferencia"].sum()))
    for _, r in pv.iterrows():
        ui.barra(r["categoria"], r["real"], r["presupuesto"], r["estado"])
    st.caption("Bien: menos del 80 % · Cuidado: 80–99 % · Completo: 100 % (normal en arriendo y cuota) · "
               "Pasado: más del 100 %.")

with t_pct:
    _seccion_porcentajes(mes)

with t_pres:
    st.markdown(f"##### Presupuesto de {nombre_mes(mes)}")
    st.caption("Los meses anteriores nunca cambian. Elige si el cambio sigue en los meses siguientes o es solo "
               "para este mes. Las categorías nuevas se crean en Miembros y categorías, desde el mes que digas.")
    alcance = st.segmented_control(
        "Aplicar el cambio a", ["desde", "mes"], default="desde", key=f"alc_{mes}",
        format_func=lambda a: f"{nombre_mes(mes)} y los siguientes" if a == "desde" else f"Solo {nombre_mes(mes)}",
        width="stretch") or "desde"
    if pv.empty:
        st.info("Este mes no tiene categorías vigentes.")
    else:
        with st.form(f"pres_{mes}", border=False):
            cols = st.columns(2)
            nuevos = {}
            for i, (_, r) in enumerate(pv.iterrows()):
                nuevos[r["id"]] = cols[i % 2].number_input(
                    r["categoria"], min_value=0, step=10_000, value=int(r["presupuesto"]), key=f"pv_{mes}_{r['id']}",
                    help=f"Gastado en {nombre_mes(mes)}: {ui.pesos(r['real'])}")
            st.caption(f"Total del mes: {ui.pesos(sum(nuevos.values()))} (antes {ui.pesos(pv['presupuesto'].sum())}). "
                       "El total se actualiza al guardar.")
            if st.form_submit_button("Guardar presupuesto", type="primary", icon=":material/check:", width="stretch"):
                cambiados = {k: v for k, v in nuevos.items()
                             if abs(v - float(pv.set_index("id").loc[k, "presupuesto"])) >= 1}
                if not cambiados:
                    st.info("No cambiaste ningún valor.")
                else:
                    try:
                        datos.guardar_presupuesto(h, c["correo"], mes, cambiados, alcance)
                        st.toast(f"Presupuesto guardado ({len(cambiados)} categoría(s)) "
                                 + (f"desde {nombre_mes(mes)}" if alcance == "desde" else f"solo para {nombre_mes(mes)}"),
                                 icon=":material/check_circle:")
                        st.rerun()
                    except (ValueError, datos.SinPermiso) as e:
                        st.error(str(e))
