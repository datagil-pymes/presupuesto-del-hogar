"""Movimientos: gastos como tarjetas agrupadas por día, con filtros, búsqueda y edición en ventana emergente."""
from datetime import date
from html import escape

import pandas as pd
import streamlit as st

from core import datos, sesion, ui
from core.vistas import meses_para_gasto, nombre_mes

DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES_MIN = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
             "noviembre", "diciembre"]
POR_PAGINA = 40

c = sesion.ctx()
h, nom = c["hogar"], c["nombres"]
gastos, cats = datos.gastos(h), datos.categorias(h)
nombres_cat = cats.set_index("id")["nombre"]
color_cat = {cid: ui.AVATAR_COLORES[i % len(ui.AVATAR_COLORES)] for i, cid in enumerate(cats["id"])}


def _dia(f: pd.Timestamp) -> str:
    hoy = pd.Timestamp(date.today())
    if f.normalize() == hoy:
        return "Hoy"
    if f.normalize() == hoy - pd.Timedelta(days=1):
        return "Ayer"
    return f"{DIAS[f.weekday()]} {f.day} de {MESES_MIN[f.month - 1]}" + (f" de {f.year}" if f.year != hoy.year else "")


# ---------------------------------------------------------------- ventanas emergentes
def _formulario_gasto(g=None) -> None:
    """Crear (g=None) o editar un gasto. Sin st.form para que los botones respondan al instante."""
    k = "nuevo" if g is None else g["id"]
    activas = datos.categorias(h, solo_activas=True)["id"].tolist()
    opciones = activas if g is None or g["id_categoria"] in activas else [g["id_categoria"]] + activas
    if not opciones:
        st.warning("No hay categorías activas. Créalas en Miembros y categorías.")
        return
    id_cat = st.selectbox("Categoría", opciones, format_func=lambda i: nombres_cat.get(i, i),
                          index=0 if g is None else opciones.index(g["id_categoria"]), key=f"g_cat_{k}")
    concepto = st.text_input("Concepto", "" if g is None else g["concepto"],
                             placeholder="Ej. Mercado D1, recibo de energía…", key=f"g_con_{k}")
    a, b = st.columns(2)
    valor = a.number_input("Valor ($)", min_value=0, step=1000, value=0 if g is None else int(g["valor"]),
                           key=f"g_val_{k}")
    fecha = b.date_input("Fecha", date.today() if g is None else g["fecha"].date(), format="DD/MM/YYYY",
                         key=f"g_fec_{k}")
    mes_g = None if g is None else g["mes"]
    auto = g is None or mes_g == f"{g['fecha']:%Y-%m}"
    opciones_mes = ["auto"] + meses_para_gasto(mes_g)
    corresponde = st.selectbox(
        "Corresponde al mes", opciones_mes, index=0 if auto else opciones_mes.index(mes_g), key=f"g_mes_{k}",
        format_func=lambda m: "El de la fecha de pago" if m == "auto" else nombre_mes(m),
        help="Ej.: la cuota de diciembre pagada el 30 de noviembre corresponde a diciembre.")
    actual = c["correo"] if g is None else g["pago"]
    pago = st.segmented_control("¿Quién pagó?", c["correos"], default=actual if actual in c["correos"] else None,
                                format_func=lambda x: nom.get(x, x), key=f"g_pag_{k}", width="stretch")
    x, y = st.columns(2)
    if x.button("Cancelar", width="stretch", key=f"g_cancel_{k}"):
        st.rerun()
    if y.button("Registrar gasto" if g is None else "Guardar cambios", type="primary", icon=":material/check:",
                width="stretch", key=f"g_ok_{k}"):
        try:
            if not pago:
                raise ValueError("Elige quién pagó.")
            mes = pd.Timestamp(fecha).strftime("%Y-%m") if corresponde == "auto" else corresponde
            if g is None:
                datos.registrar_gasto(h, c["correo"], fecha, id_cat, concepto, valor, pago, mes=mes)
            else:
                datos.editar_gasto(h, c["correo"], g["id"], id_categoria=id_cat, fecha=fecha,
                                   concepto=concepto.strip(), valor=valor, pago=pago, mes=mes)
            st.session_state["_mov_ir_a"] = mes   # abrir el mes del gasto
            st.session_state["_aviso_mov"] = ("Gasto registrado" if g is None else "Gasto actualizado") + \
                f": {ui.pesos(valor)} en {nombre_mes(mes)}"
            st.rerun()
        except (ValueError, datos.SinPermiso) as e:
            st.error(str(e))


@st.dialog("Registrar gasto")
def _nuevo() -> None:
    _formulario_gasto()


@st.dialog("Editar gasto")
def _editar(g) -> None:
    _formulario_gasto(g)


@st.dialog("¿Borrar este gasto?")
def _borrar(g) -> None:
    ui.aviso(g["concepto"] or nombres_cat.get(g["id_categoria"], ""),
             f"{g['fecha']:%d/%m/%Y} · {nombres_cat.get(g['id_categoria'], '')} · pagó {nom.get(g['pago'], g['pago'])}",
             "peligro", ui.pesos(g["valor"]))
    st.caption("Se borra para todos los miembros del hogar y cambia las cuentas entre ustedes. No se puede deshacer.")
    a, b = st.columns(2)
    if a.button("Cancelar", width="stretch", key=f"b_cancel_{g['id']}"):
        st.rerun()
    with b, st.container(key=f"danger_borrar_{g['id']}"):
        if st.button("Sí, borrar", type="primary", icon=":material/delete:", width="stretch", key=f"b_ok_{g['id']}"):
            datos.eliminar_gasto(h, c["correo"], g["id"])
            st.session_state["_aviso_mov"] = "Gasto borrado"
            st.rerun()


# ---------------------------------------------------------------- encabezado y filtros
if aviso := st.session_state.pop("_aviso_mov", None):
    st.toast(aviso, icon=":material/check_circle:")

hoy = date.today().strftime("%Y-%m")
meses = sorted(set(gastos["mes"]) | {hoy}, reverse=True) if not gastos.empty else [hoy]
opciones_periodo = ["todo"] + meses
# Un gasto recién guardado (aquí o en Registrar gasto) pide abrir su mes; la clave del selector no se puede
# cambiar después de dibujarlo, por eso se pasa por "_mov_ir_a" y se aplica aquí, antes del selector.
if (ir_a := st.session_state.pop("_mov_ir_a", None)) in opciones_periodo:
    st.session_state["mov_periodo"] = ir_a
if st.session_state.get("mov_periodo") not in opciones_periodo:
    # Abre en el mes del último gasto REGISTRADO (no el de fecha más reciente): así lo recién guardado
    # siempre se ve, aunque tenga fecha de otro mes.
    ultimo = gastos.sort_values("registrado_en", ascending=False).iloc[0]["mes"] if not gastos.empty else None
    st.session_state["mov_periodo"] = ultimo or hoy

cab, accion = st.columns([3, 1.2], vertical_alignment="bottom")
with cab:
    ui.encabezado("Movimientos", "Los gastos de la casa. Toca Editar o Borrar en cualquiera.")
if accion.button("Registrar gasto", type="primary", icon=":material/add:", width="stretch"):
    _nuevo()

f1, f2, f3 = st.columns([1.1, 1.6, 1.3])
periodo = f1.selectbox("Periodo", opciones_periodo, key="mov_periodo",
                       format_func=lambda m: "Todos los meses" if m == "todo" else nombre_mes(m))
buscar = f2.text_input("Buscar", placeholder="Concepto, categoría o quién pagó", key="mov_buscar",
                       label_visibility="visible")
quien = f3.segmented_control("Pagó", ["todos"] + c["correos"], default="todos", key="mov_quien",
                             format_func=lambda x: "Todos" if x == "todos" else nom.get(x, x), width="stretch") or "todos"
fil_cat = st.pills("Categorías", cats["id"].tolist(), selection_mode="multi", key="mov_cats",
                   format_func=lambda i: nombres_cat.get(i, i), label_visibility="collapsed")

v = gastos if periodo == "todo" else gastos[gastos["mes"] == periodo]
if fil_cat:
    v = v[v["id_categoria"].isin(fil_cat)]
if quien != "todos":
    v = v[v["pago"] == quien]
if buscar.strip():
    t = buscar.strip().lower()
    texto = (v["concepto"].astype(str) + " " + v["id_categoria"].map(nombres_cat).fillna("") + " "
             + v["pago"].map(nom).fillna(v["pago"])).str.lower()
    v = v[texto.str.contains(t, regex=False)]
v = v.sort_values(["fecha", "registrado_en"], ascending=False)

k1, k2, k3 = ui.kpis("movimientos", 3)
k1.metric("Total", ui.pesos(v["valor"].sum()))
k2.metric("Gastos", len(v))
mayor = v.groupby("pago")["valor"].sum().sort_values(ascending=False) if not v.empty else pd.Series(dtype=float)
k3.metric(f"Pagó más: {nom.get(mayor.index[0], mayor.index[0])}" if not mayor.empty else "Pagó más",
          ui.pesos(mayor.iloc[0]) if not mayor.empty else "—")

# ---------------------------------------------------------------- lista
if v.empty:
    hay_otros = not gastos.empty and periodo != "todo"
    ui.aviso("No hay gastos con estos filtros",
             "Prueba con 'Todos los meses' en Periodo." if hay_otros else "Registra el primero con el botón de arriba.",
             "marca")
limite = st.session_state.get("mov_limite", POR_PAGINA)
dia_actual = None
for _, g in v.head(limite).iterrows():
    if g["fecha"].normalize() != dia_actual:
        dia_actual = g["fecha"].normalize()
        total_dia = v.loc[v["fecha"].dt.normalize() == dia_actual, "valor"].sum()
        st.markdown(f"<div class='dg-dia'><span>{_dia(g['fecha'])}</span><span>{ui.pesos(total_dia)}</span></div>",
                    unsafe_allow_html=True)
    cat = nombres_cat.get(g["id_categoria"], "Sin categoría")
    color = color_cat.get(g["id_categoria"], "#64748B")
    with ui.tarjeta(f"mov_{g['id']}"):
        info, botones = st.columns([3, 1.4], vertical_alignment="center")
        info.markdown(
            f"<div class='dg-mov'><div class='dg-mov-punto' style='background:{color}'></div><div class='dg-mov-cuerpo'>"
            f"<div class='dg-mov-cab'><span class='dg-mov-concepto'>{escape(g['concepto'] or cat)}</span>"
            f"<span class='dg-mov-valor'>{ui.pesos(g['valor'])}</span></div>"
            f"<div class='dg-fila-chips'>{ui.chip(cat, 'marca')}{ui.chip('Pagó ' + nom.get(g['pago'], g['pago']), 'neutro')}"
            + ("" if g["mes"] == f"{g['fecha']:%Y-%m}" else ui.chip(f"Corresponde a {nombre_mes(g['mes'])}", "alerta"))
            + "</div></div></div>", unsafe_allow_html=True)
        with botones, st.container(horizontal=True, horizontal_alignment="right", gap="small"):
            if st.button("Editar", icon=":material/edit:", key=f"ed_{g['id']}"):
                _editar(g)
            with st.container(key=f"danger_del_{g['id']}"):
                if st.button("", icon=":material/delete:", key=f"del_{g['id']}", help="Borrar"):
                    _borrar(g)
if len(v) > limite:
    if st.button(f"Ver más ({len(v) - limite} restantes)", icon=":material/expand_more:", width="stretch"):
        st.session_state["mov_limite"] = limite + POR_PAGINA
        st.rerun()

# ---------------------------------------------------------------- pagos entre miembros
p = datos.pagos(h)
if not p.empty and periodo != "todo":
    p = p[p["fecha"].dt.strftime("%Y-%m") == periodo]
if not p.empty:
    st.markdown("##### Pagos entre ustedes")
    for _, r in p.sort_values("fecha", ascending=False).iterrows():
        ui.aviso(f"{nom.get(r['de'], r['de'])} le pagó a {nom.get(r['para'], r['para'])}",
                 f"{r['fecha']:%d/%m/%Y} · {r['nota']}", "ok", ui.pesos(r["valor"]))
    st.page_link("paginas/cuadre.py", label="Ver cuentas entre nosotros", icon=":material/handshake:")
