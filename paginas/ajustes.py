"""Miembros y categorías: invitaciones, roles, categorías del hogar y reparto fijo."""
import pandas as pd
import streamlit as st

from core import datos, reparto, sesion, ui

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
    cats = datos.categorias(h)
    tabla = pd.DataFrame({"id": cats["id"], "nombre": cats["nombre"], "reparto": cats["reparto"],
                          "presupuesto": cats["presupuesto"], "activa": cats["activa"], "fijos": cats["fijos"]})
    edit = st.data_editor(
        tabla, num_rows="dynamic" if c["admin"] else "fixed", disabled=not c["admin"], hide_index=True,
        width="stretch", key="cats",
        column_config={"id": None, "fijos": None,
                       "nombre": st.column_config.TextColumn("Categoría", required=True),
                       "reparto": st.column_config.SelectboxColumn("Reparto", options=list(reparto.REPARTOS),
                                                                   default="porcentaje", required=True,
                                                                   help="porcentaje = según el % del mes · iguales = "
                                                                        "partes iguales · fijo = % fijo por persona"),
                       "presupuesto": st.column_config.NumberColumn("Presupuesto mensual ($)", min_value=0,
                                                                    step=10000, format="localized"),
                       "activa": st.column_config.CheckboxColumn("Activa", default=True)})
    st.caption("Para no perder el historial, una categoría no se borra: desmarca 'Activa'. El orden de la tabla "
               "es el orden en las pantallas.")
    if c["admin"] and st.button("Guardar categorías", type="primary"):
        datos.guardar_categorias(h, c["correo"], edit)
        st.toast("Categorías guardadas", icon=":material/check_circle:")
        st.rerun()

    fijas = cats[cats["reparto"] == "fijo"]
    if c["admin"] and not fijas.empty:
        st.markdown("##### Porcentaje fijo por persona")
        for _, r in fijas.iterrows():
            actual = reparto.leer_fijos(r["fijos"], c["correos"])
            with st.form(f"fijo_{r['id']}"):
                st.markdown(f"**{r['nombre']}**")
                cols = st.columns(len(c["correos"]))
                partes = {k: col.number_input(nom.get(k, k), 0.0, 100.0, round(actual[k] * 100, 1), 1.0,
                                              key=f"f_{r['id']}_{k}") for col, k in zip(cols, c["correos"])}
                if st.form_submit_button("Guardar"):
                    if abs(sum(partes.values()) - 100) > 0.01:
                        st.error("Los porcentajes deben sumar 100 %.")
                    else:
                        datos.guardar_fijos(h, c["correo"], r["id"], {k: v / 100 for k, v in partes.items()})
                        st.rerun()

with t_hog:
    for _, r in datos.hogares_de(c["correo"]).iterrows():
        ui.aviso(r["nombre"], f"Creado el {r['creado_en'][:10]}", "marca" if r["id"] == h else "ok")
    if c["puede_crear"]:
        with st.form("nuevo_hogar", clear_on_submit=True):
            nombre = st.text_input("Nombre del nuevo hogar", placeholder="Ej. Casa de mis papás")
            if st.form_submit_button("Crear hogar", icon=":material/add_home:") and nombre.strip():
                st.session_state["hogar"] = datos.crear_hogar(nombre, c["correo"], c["nombre"])
                st.rerun()
