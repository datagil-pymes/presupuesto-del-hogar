"""Miembros y categorías: invitaciones, roles, categorías del hogar y reparto fijo."""
from html import escape

import streamlit as st

from core import datos, reparto, sesion, ui
from core.vistas import nombre_mes

# ---------------------------------------------------------------- categorías
REPARTO_INFO = {
    "porcentaje": (":material/percent:", "Según el % del mes", "Cada uno paga según el porcentaje que definan ese mes."),
    "iguales": (":material/balance:", "Partes iguales", "Se divide igual entre todos los miembros."),
    "fijo": (":material/tune:", "Porcentaje fijo", "Tú defines un % para cada persona que no cambia de mes a mes."),
}


def _dialogo_categoria(c: dict, cat=None) -> None:
    """Formulario de crear/editar. Sin st.form para que el reparto fijo reaccione al instante."""
    nom, correos = c["nombres"], c["correos"]
    k = cat["id"] if cat is not None else "nueva"
    nombre = st.text_input("Nombre", value="" if cat is None else cat["nombre"],
                           placeholder="Ej. Servicios, Internet, Mascotas…", key=f"dc_nom_{k}")
    reparto_sel = st.segmented_control(
        "¿Cómo se reparte?", list(REPARTO_INFO), default="porcentaje" if cat is None else cat["reparto"],
        format_func=lambda r: REPARTO_INFO[r][1], key=f"dc_rep_{k}", width="stretch") or "porcentaje"
    st.caption(REPARTO_INFO[reparto_sel][2])

    fijos = None
    if reparto_sel == "fijo":
        actual = reparto.leer_fijos("" if cat is None else cat["fijos"], correos)
        cols = st.columns(len(correos))
        partes = {k2: col.number_input(f"{nom.get(k2, k2)} (%)", 0.0, 100.0, round(actual[k2] * 100, 1), 5.0,
                                       key=f"dc_fijo_{k}_{k2}") for col, k2 in zip(cols, correos)}
        suma = sum(partes.values())
        if abs(suma - 100) > 0.01:
            st.markdown(ui.chip(f"Suman {suma:g} %: deben sumar 100 %", "peligro"), unsafe_allow_html=True)
        else:
            st.markdown(ui.chip("Suman 100 %", "exito"), unsafe_allow_html=True)
        fijos = {k2: v / 100 for k2, v in partes.items()}

    hoy = datos.mes_actual()
    desde = None
    if cat is None:
        opciones = reparto.rango_meses(reparto.sumar_meses(hoy, -12), reparto.sumar_meses(hoy, 6))[::-1]
        desde = st.selectbox("Existe desde", opciones, index=opciones.index(hoy), key=f"dc_desde_{k}",
                             format_func=nombre_mes,
                             help="Antes de este mes la categoría no aparece en el presupuesto ni en el resumen.")
        valor_actual = 0
    else:
        valor_actual = reparto.presupuesto_categoria(cat, datos.del_hogar("Presupuestos", c["hogar"]), hoy)
    presupuesto = st.number_input(
        "Presupuesto mensual ($)" if cat is None else f"Presupuesto mensual desde {nombre_mes(hoy)} ($)",
        min_value=0, step=10_000, value=int(valor_actual), key=f"dc_pres_{k}",
        help="Cuánto planean gastar al mes." if cat is None else
             "Si lo cambias, aplica desde este mes en adelante: los meses anteriores conservan su presupuesto. "
             "Para un mes puntual, usa Presupuesto del mes.")
    activa = True if cat is None else st.toggle("Activa (aparece al registrar gastos)", value=bool(cat["activa"]),
                                                key=f"dc_act_{k}")

    a, b = st.columns(2)
    if a.button("Cancelar", width="stretch", key=f"dc_cancel_{k}"):
        st.rerun()
    if b.button("Crear categoría" if cat is None else "Guardar cambios", type="primary", width="stretch",
                icon=":material/check:", key=f"dc_ok_{k}"):
        try:
            datos.guardar_categoria(c["hogar"], c["correo"], None if cat is None else cat["id"], nombre,
                                    reparto_sel, presupuesto, activa, fijos, desde=desde)
            st.session_state["_aviso_cat"] = f"Categoría '{nombre.strip()}' " + ("creada" if cat is None else "guardada")
            st.rerun()
        except (ValueError, datos.SinPermiso) as e:
            st.error(str(e))


@st.dialog("Nueva categoría")
def _nueva_categoria(c: dict) -> None:
    _dialogo_categoria(c)


@st.dialog("Editar categoría")
def _editar_categoria(c: dict, cat) -> None:
    _dialogo_categoria(c, cat)


def _detalle_reparto(cat, c: dict) -> str:
    if cat["reparto"] != "fijo":
        return REPARTO_INFO.get(cat["reparto"], ("", cat["reparto"], ""))[1]
    f = reparto.leer_fijos(cat["fijos"], c["correos"])
    return " · ".join(f"{c['nombres'].get(k, k)} {v * 100:.0f} %" for k, v in f.items())


def _seccion_categorias(c: dict) -> None:
    h = c["hogar"]
    if aviso := st.session_state.pop("_aviso_cat", None):
        st.toast(aviso, icon=":material/check_circle:")
    cats = datos.categorias(h)
    activas = cats[cats["activa"]]
    hoy = datos.mes_actual()
    pres_hoy = reparto.presupuesto_mes(cats, datos.del_hogar("Presupuestos", h), hoy)
    pres_tabla = datos.del_hogar("Presupuestos", h)

    cab, accion = st.columns([3, 1.2], vertical_alignment="center")
    with cab:
        vista = st.segmented_control("Ver", ["Activas", "Inactivas", "Todas"], default="Activas",
                                     label_visibility="collapsed", key="cat_vista") or "Activas"
    if c["admin"] and accion.button("Nueva categoría", type="primary", icon=":material/add:", width="stretch"):
        _nueva_categoria(c)

    k1, k2 = ui.kpis("categorias", 2)
    k1.metric("Categorías activas", len(activas), help=f"{len(cats) - len(activas)} inactivas")
    k2.metric(f"Presupuesto de {nombre_mes(hoy).split()[0].lower()}", ui.pesos(pres_hoy.sum()),
              help="Suma de las categorías vigentes este mes.")

    lista = {"Activas": activas, "Inactivas": cats[~cats["activa"]], "Todas": cats}[vista]
    if lista.empty:
        st.info("No hay categorías inactivas." if vista == "Inactivas" else "Todavía no hay categorías.")
    orden_ids = cats["id"].tolist()
    for _, cat in lista.iterrows():
        pos = orden_ids.index(cat["id"])
        icono = REPARTO_INFO.get(cat["reparto"], (":material/category:",))[0]
        with ui.tarjeta(f"cat_{cat['id']}"):
            info, botones = st.columns([3, 2], vertical_alignment="center")
            chips = ui.chip(_detalle_reparto(cat, c), "marca")
            valor_hoy = reparto.presupuesto_categoria(cat, pres_tabla, hoy)
            chips += ui.chip(f"{ui.pesos(valor_hoy)} al mes", "neutro") if valor_hoy else \
                ui.chip("Sin presupuesto", "neutro")
            desde_c, hasta_c = str(cat.get("desde", "") or ""), str(cat.get("hasta", "") or "")
            if reparto.es_mes(desde_c) and desde_c > hoy:
                chips += ui.chip(f"Empieza en {nombre_mes(desde_c)}", "alerta")
            if not cat["activa"]:
                chips += ui.chip(f"Inactiva desde {nombre_mes(reparto.sumar_meses(hasta_c, 1))}"
                                 if reparto.es_mes(hasta_c) else "Inactiva", "peligro")
            info.markdown(f"<div class='dg-cat'><div class='dg-cat-nombre'>{escape(cat['nombre'])}</div>"
                          f"<div class='dg-fila-chips'>{chips}</div></div>", unsafe_allow_html=True)
            if not c["admin"]:
                continue
            with botones, st.container(horizontal=True, horizontal_alignment="right", gap="small"):
                if st.button("", icon=":material/arrow_upward:", key=f"sube_{cat['id']}", help="Subir",
                             disabled=pos == 0):
                    datos.mover_categoria(h, c["correo"], cat["id"], -1)
                    st.rerun()
                if st.button("", icon=":material/arrow_downward:", key=f"baja_{cat['id']}", help="Bajar",
                             disabled=pos == len(orden_ids) - 1):
                    datos.mover_categoria(h, c["correo"], cat["id"], 1)
                    st.rerun()
                if st.button("Editar", icon=":material/edit:", key=f"edita_{cat['id']}"):
                    _editar_categoria(c, cat)
                if cat["activa"]:
                    with st.container(key=f"danger_desact_{cat['id']}"):
                        if st.button("", icon=":material/visibility_off:", key=f"desact_{cat['id']}",
                                     help="Desactivar desde este mes: deja de aparecer al registrar gastos y en el "
                                          "presupuesto; los meses anteriores la conservan"):
                            datos.activar_categoria(h, c["correo"], cat["id"], False)
                            st.session_state["_aviso_cat"] = f"'{cat['nombre']}' quedó inactiva"
                            st.rerun()
                elif st.button("Activar", icon=":material/visibility:", key=f"act_{cat['id']}"):
                    datos.activar_categoria(h, c["correo"], cat["id"], True)
                    st.session_state["_aviso_cat"] = f"'{cat['nombre']}' está activa de nuevo"
                    st.rerun()
    st.caption("Las categorías no se borran para no perder el historial: desactívalas y desaparecen desde este mes. "
               "Los valores de las tarjetas son los de este mes. Las flechas cambian el orden en las pantallas.")


c = sesion.ctx()
h, nom = c["hogar"], c["nombres"]
ui.encabezado("Miembros y categorías", c["nombre_hogar"] + (" · eres administrador" if c["admin"] else ""))
if not c["admin"]:
    st.caption("Solo los administradores del hogar pueden invitar personas o cambiar categorías.")

t_mie, t_cat, t_hog = st.tabs(["Miembros", "Categorías", "Hogares"])

with t_mie:
    m = datos.miembros(h)
    for i, r in m.iterrows():
        chips = ui.chip("Administrador" if r["rol"] == "admin" else "Miembro", "marca")
        chips += ui.chip("Invitado: aún no entra", "alerta") if r["estado"] == "invitado" else ""
        a, b = st.columns([5, 1.3], vertical_alignment="center")
        with a:
            ui.fila_persona(r["nombre"] or r["correo"], i, chips, r["correo"])
        if c["admin"] and r["correo"] != c["correo"]:
            with b, st.popover("Opciones", icon=":material/more_horiz:"):
                nuevo_rol = "miembro" if r["rol"] == "admin" else "admin"
                if st.button("Hacer administrador" if nuevo_rol == "admin" else "Quitar administrador",
                             key=f"rol_{r['id']}"):
                    datos.cambiar_rol(h, c["correo"], r["id"], nuevo_rol)
                    st.rerun()
                with st.container(key=f"danger_quitar_{r['id']}"):
                    if st.button("Quitar del hogar", key=f"quitar_{r['id']}"):
                        datos.quitar_miembro(h, c["correo"], r["id"])
                        st.rerun()
    if c["admin"]:
        with st.form("invitar", clear_on_submit=True):
            st.markdown("##### Invitar a alguien")
            a, b = st.columns(2)
            correo = a.text_input("Correo de Google", placeholder="nombre@gmail.com")
            nombre = b.text_input("Nombre", placeholder="Cómo lo verán los demás")
            rol = st.radio("Rol", ["miembro", "admin"], horizontal=True,
                           format_func=lambda x: "Miembro" if x == "miembro" else "Administrador")
            if st.form_submit_button("Invitar", type="primary", icon=":material/person_add:"):
                try:
                    datos.invitar(h, c["correo"], correo, nombre, rol)
                    st.toast(f"{correo} quedó invitado. Que entre con ese correo de Google.",
                             icon=":material/check_circle:")
                    st.rerun()
                except (ValueError, datos.SinPermiso) as e:
                    st.error(str(e))
        st.caption("La app no envía correos: avísale a la persona que entre con ese correo a la dirección de la app.")

with t_cat:
    _seccion_categorias(c)

with t_hog:
    for _, r in datos.hogares_de(c["correo"]).iterrows():
        ui.aviso(r["nombre"], f"Creado el {r['creado_en'][:10]}", "marca" if r["id"] == h else "ok")
    if c["puede_crear"]:
        with st.form("nuevo_hogar", clear_on_submit=True):
            nombre = st.text_input("Nombre del nuevo hogar", placeholder="Ej. Casa de mis papás")
            if st.form_submit_button("Crear hogar", icon=":material/add_home:") and nombre.strip():
                st.session_state["_ir_hogar"] = datos.crear_hogar(nombre, c["correo"], c["nombre"])
                st.rerun()
