"""Registrar gasto: formulario corto pensado para el celular."""
from datetime import date

import pandas as pd
import streamlit as st

from core import datos, sesion, ui
from core.vistas import meses_para_gasto, nombre_mes

c = sesion.ctx()
h, nom = c["hogar"], c["nombres"]
cats = datos.categorias(h, solo_activas=True)
ui.encabezado("Registrar gasto", "Fecha, categoría, valor y quién pagó. El reparto se calcula solo.")

if cats.empty:
    st.warning("El hogar no tiene categorías activas. Créalas en Miembros y categorías.")
    st.stop()

izq, der = ui.lados("registrar", (1.1, 1))
with izq:
    with st.form("gasto", clear_on_submit=True):
        id_cat = st.selectbox("Categoría", cats["id"].tolist(),
                              format_func=lambda i: cats.set_index("id").loc[i, "nombre"])
        concepto = st.text_input("Concepto", placeholder="Ej. Mercado D1, recibo de energía…")
        a, b = st.columns(2)
        valor = a.number_input("Valor ($)", min_value=0, step=1000, value=0)
        fecha = b.date_input("Fecha", date.today(), format="DD/MM/YYYY")
        corresponde = st.selectbox(
            "Corresponde al mes", ["auto"] + meses_para_gasto(),
            format_func=lambda m: "El de la fecha de pago" if m == "auto" else nombre_mes(m),
            help="Ej.: la cuota de diciembre pagada el 30 de noviembre corresponde a diciembre. Ese mes es el que "
                 "cuenta en el presupuesto, el reparto y el resumen.")
        pago = st.radio("¿Quién pagó?", c["correos"], index=c["correos"].index(c["correo"]),
                        format_func=lambda x: nom.get(x, x), horizontal=True)
        if st.form_submit_button("Guardar gasto", type="primary", icon=":material/check:", width="stretch"):
            try:
                mes = pd.Timestamp(fecha).strftime("%Y-%m") if corresponde == "auto" else corresponde
                datos.registrar_gasto(h, c["correo"], fecha, id_cat, concepto, valor, pago, mes=mes)
                st.toast(f"Gasto guardado: {ui.pesos(valor)} en {nombre_mes(mes)}", icon=":material/check_circle:")
                st.session_state["_mov_ir_a"] = mes   # Movimientos abre el mes del gasto
            except (ValueError, datos.SinPermiso) as e:
                st.error(str(e))

with der:
    st.markdown("##### Lo último que se registró")
    g = datos.gastos(h).sort_values("registrado_en", ascending=False).head(8)
    nombres_cat = datos.categorias(h).set_index("id")["nombre"]
    for _, r in g.iterrows():
        ui.aviso(r["concepto"] or nombres_cat.get(r["id_categoria"], ""),
                 f"{r['fecha']:%d/%m/%Y} · {nombres_cat.get(r['id_categoria'], '')} · pagó {nom.get(r['pago'], r['pago'])}"
                 + ("" if r["mes"] == f"{r['fecha']:%Y-%m}" else f" · corresponde a {nombre_mes(r['mes'])}"),
                 "marca", ui.pesos(r["valor"]))
