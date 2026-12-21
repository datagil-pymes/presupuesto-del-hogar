"""Registrar gasto: formulario corto pensado para el celular."""
from datetime import date

import streamlit as st

from core import datos, sesion, ui

c = sesion.ctx()
h, nom = c["hogar"], c["nombres"]
cats = datos.categorias(h, solo_activas=True)
ui.encabezado("Registrar gasto", "Fecha, categoría, valor y quién pagó. El reparto se calcula solo.")

if cats.empty:
    st.warning("El hogar no tiene categorías activas. Créalas en Miembros y categorías.")
    st.stop()

izq, der = st.columns([1.1, 1], gap="large")
with izq:
    with st.form("gasto", clear_on_submit=True):
        id_cat = st.selectbox("Categoría", cats["id"].tolist(),
                              format_func=lambda i: cats.set_index("id").loc[i, "nombre"])
        concepto = st.text_input("Concepto", placeholder="Ej. Mercado D1, recibo de energía…")
        a, b = st.columns(2)
        valor = a.number_input("Valor ($)", min_value=0, step=1000, value=0)
        fecha = b.date_input("Fecha", date.today(), format="DD/MM/YYYY")
        pago = st.radio("¿Quién pagó?", c["correos"], index=c["correos"].index(c["correo"]),
                        format_func=lambda x: nom.get(x, x), horizontal=True)
        if st.form_submit_button("Guardar gasto", type="primary", icon=":material/check:", width="stretch"):
            try:
                datos.registrar_gasto(h, c["correo"], fecha, id_cat, concepto, valor, pago)
                st.toast(f"Gasto guardado: {ui.pesos(valor)}", icon=":material/check_circle:")
            except (ValueError, datos.SinPermiso) as e:
                st.error(str(e))

with der:
    st.markdown("##### Lo último que se registró")
    g = datos.gastos(h).sort_values("registrado_en", ascending=False).head(8)
    nombres_cat = datos.categorias(h).set_index("id")["nombre"]
    for _, r in g.iterrows():
        ui.aviso(r["concepto"] or nombres_cat.get(r["id_categoria"], ""),
                 f"{r['fecha']:%d/%m/%Y} · {nombres_cat.get(r['id_categoria'], '')} · pagó {nom.get(r['pago'], r['pago'])}",
                 "marca", ui.pesos(r["valor"]))
