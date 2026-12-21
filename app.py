"""Presupuesto del hogar · Datágil — punto de entrada.

    streamlit run app.py                         (con secrets: Google y el Sheet real)
    $env:PRESUPUESTO_LOCAL_CORREO="a@x.com,b@x.com"; streamlit run app.py   (tu Sheet, sin Google)
    $env:PRESUPUESTO_DEMO="1"; streamlit run app.py   (demo en memoria, sin Google)
"""
from pathlib import Path

import streamlit as st

from core import datos, estilos, sesion, sheets, ui

st.set_page_config(page_title="Presupuesto del hogar · Datágil", page_icon="🏠", layout="wide")
estilos.inyectar()
st.logo(str(Path(__file__).resolve().parent / "assets" / "logo.svg"), size="large")

u = sesion.usuario()

# ---------------------------------------------------------------- pantalla de entrada
if u is None:
    # Tarjeta centrada por CSS (st-key-card_login), sin columnas: se adapta a cualquier pantalla.
    with ui.tarjeta("login"):
        st.markdown("<div class='dg-login-acento'></div>", unsafe_allow_html=True)
        ui.encabezado("Presupuesto del hogar", "Gastos de la casa, presupuesto y cuentas claras entre todos")
        if sesion.login_configurado():
            st.button("Entrar con Google", type="primary", icon=":material/login:", on_click=st.login,
                      width="stretch")
            st.caption("Solo se usan tu correo y tu nombre. Entran únicamente los correos invitados.")
        else:
            st.error("Falta configurar el login de Google ([auth] en .streamlit/secrets.toml). Para probar sin "
                     "Google: `$env:PRESUPUESTO_LOCAL_CORREO=\"tu@correo.com\"` (con tu Sheet) o "
                     "`$env:PRESUPUESTO_DEMO=\"1\"` (datos de ejemplo).")
    st.stop()

correo = u["correo"]
if not sesion.puede_entrar(correo):
    ui.encabezado("Aún no tienes invitación", f"Entraste como {correo}")
    st.write("Pídele al administrador de tu hogar que te invite con este correo y vuelve a entrar.")
    st.button("Salir", on_click=sesion.salir)
    st.stop()

datos.activar_si_invitado(correo, u["nombre"])
mis_hogares = datos.hogares_de(correo)

# ---------------------------------------------------------------- barra lateral
id_hogar = None
if not mis_hogares.empty:
    ids = mis_hogares["id"].tolist()
    # Un hogar recién creado pide abrirse; el selector "hogar" no se puede cambiar después de dibujarlo,
    # por eso se pasa por "_ir_hogar" y se aplica aquí, antes del selector.
    if (nuevo := st.session_state.pop("_ir_hogar", None)) in ids:
        st.session_state["hogar"] = nuevo
    if st.session_state.get("hogar") not in ids:
        st.session_state["hogar"] = ids[0]
    if len(ids) > 1:
        st.sidebar.selectbox("Hogar", ids, key="hogar",
                             format_func=lambda i: mis_hogares.set_index("id").loc[i, "nombre"])
    id_hogar = st.session_state["hogar"]

with st.sidebar:
    if sheets.modo_demo():
        st.caption("Modo demo: los datos viven en memoria y se borran al reiniciar.")
    st.markdown(f"<div class='dg-fila-persona'>{ui.avatar(u['nombre'], 0)}"
                f"<span class='dg-fila-nombre'>{u['nombre']}<br>"
                f"<span style='font-weight:500;font-size:12px'>{correo}</span></span></div>",
                unsafe_allow_html=True)
    st.button("Salir", icon=":material/logout:", on_click=sesion.salir, width="stretch")

if id_hogar:
    nom = datos.nombres(id_hogar)
    sesion.guardar_contexto(hogar=id_hogar, nombre_hogar=mis_hogares.set_index("id").loc[id_hogar, "nombre"],
                            correo=correo, nombre=u["nombre"], admin=datos.es_admin(id_hogar, correo),
                            nombres=nom, correos=list(nom), puede_crear=sesion.puede_crear_hogar(correo))
    paginas = {
        "Casa": [
            st.Page("paginas/inicio.py", title="Inicio", icon=":material/home:", default=True),
            st.Page("paginas/registrar.py", title="Registrar gasto", icon=":material/add_circle:", url_path="registrar"),
            st.Page("paginas/movimientos.py", title="Movimientos", icon=":material/receipt_long:", url_path="movimientos"),
        ],
        "Plan": [
            st.Page("paginas/presupuesto.py", title="Presupuesto del mes", icon=":material/donut_small:",
                    url_path="presupuesto"),
            st.Page("paginas/cuadre.py", title="Cuentas entre nosotros", icon=":material/handshake:", url_path="cuadre"),
            st.Page("paginas/resumen.py", title="Resumen", icon=":material/insights:", url_path="resumen"),
        ],
        "Hogar": [st.Page("paginas/ajustes.py", title="Miembros y categorías", icon=":material/settings:",
                          url_path="ajustes")],
    }
else:
    sesion.guardar_contexto(hogar=None, correo=correo, nombre=u["nombre"],
                            puede_crear=sesion.puede_crear_hogar(correo))
    paginas = [st.Page("paginas/crear_hogar.py", title="Crear hogar", icon=":material/add_home:", default=True)]

st.navigation(paginas).run()
