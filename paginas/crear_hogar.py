"""Primer paso de un administrador: crear su hogar."""
import streamlit as st

from core import datos, sesion, ui

c = st.session_state.get("_ctx", {})
ui.encabezado(f"Bienvenido, {c.get('nombre', '')}", "Crea tu hogar para empezar a registrar gastos")
if not c.get("puede_crear"):
    st.info("Todavía no perteneces a ningún hogar. Pídele a un administrador que te invite.")
    st.stop()
with ui.tarjeta("crear"):
    with st.form("crear"):
        nombre = st.text_input("Nombre del hogar", placeholder="Ej. Casa Christian y Laura")
        st.caption("Se crea con tres categorías: Arriendo y Mercado y aseo (según el % del mes) y Cuota "
                   "apartamento (Fideicomiso) en partes iguales. Luego invitas a los demás.")
        if st.form_submit_button("Crear hogar", type="primary", icon=":material/add_home:") and nombre.strip():
            st.session_state["_ir_hogar"] = datos.crear_hogar(nombre, c["correo"], c["nombre"])
            st.rerun()
