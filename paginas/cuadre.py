"""Cuentas entre nosotros: quién pagó, cuánto le tocaba, quién le debe a quién y pagos entre miembros."""
from datetime import date

import streamlit as st

from core import datos, reparto, sesion, ui
from core.vistas import nombre_mes

c = sesion.ctx()
h, nom = c["hogar"], c["nombres"]
gastos, cats = datos.gastos(h), datos.categorias(h)
pcts, pagos = datos.del_hogar("Porcentajes", h), datos.pagos(h)

cab, sel = st.columns([3, 1], vertical_alignment="bottom")
with cab:
    ui.encabezado("Cuentas entre nosotros", "Lo que pagó cada uno contra lo que le tocaba")
meses = sorted(gastos["fecha"].dt.strftime("%Y-%m").unique(), reverse=True) if not gastos.empty else []
periodo = sel.selectbox("Periodo", ["todo"] + meses, format_func=lambda m: "Todo (para saldar)" if m == "todo"
                        else nombre_mes(m))

g, p = gastos, pagos
if periodo != "todo":
    g = gastos[gastos["fecha"].dt.strftime("%Y-%m") == periodo]
    p = pagos[pagos["fecha"].dt.strftime("%Y-%m") == periodo] if not pagos.empty else pagos
t = reparto.cuadre(g, cats, pcts, p, c["correos"])

izq, der = st.columns([1.15, 1], gap="large")
with izq:
    st.markdown("##### Cada uno")
    for i, r in t.iterrows():
        with ui.tarjeta(f"persona_{i}"):
            ui.fila_persona(nom.get(r["correo"], r["correo"]), i, ui.chip_saldo(r["saldo"]),
                            f"Pagó {ui.pesos(r['pago'])} · le tocaba {ui.pesos(r['le_toca'])}"
                            + (f" · envió {ui.pesos(r['envio'])}" if r["envio"] else "")
                            + (f" · recibió {ui.pesos(r['recibio'])}" if r["recibio"] else ""))
    if periodo != "todo":
        st.caption("Vista de un solo mes: para saber cuánto saldar, mira 'Todo'.")

with der:
    st.markdown("##### Para quedar a paz y salvo")
    trans = reparto.simplificar(t.set_index("correo")["saldo"].to_dict())
    if not trans:
        ui.aviso("Nadie le debe a nadie", "", "ok")
    for de, para, v in trans:
        ui.transferencia(nom.get(de, de), nom.get(para, para), v)

    sugerido = trans[0] if trans else (c["correos"][0], c["correos"][-1], 0)
    with st.form("pago", clear_on_submit=True):
        st.markdown("##### Registrar un pago entre nosotros")
        a, b = st.columns(2)
        de = a.selectbox("Quién pagó", c["correos"], index=c["correos"].index(sugerido[0]),
                         format_func=lambda x: nom.get(x, x))
        para = b.selectbox("A quién", c["correos"], index=c["correos"].index(sugerido[1]),
                           format_func=lambda x: nom.get(x, x))
        a, b = st.columns(2)
        valor = a.number_input("Valor ($)", min_value=0, step=1000, value=int(sugerido[2]))
        fecha = b.date_input("Fecha", date.today(), format="DD/MM/YYYY")
        nota = st.text_input("Nota", placeholder="Ej. Cuadre de enero")
        if st.form_submit_button("Guardar pago", type="primary", width="stretch"):
            try:
                datos.registrar_pago(h, c["correo"], fecha, de, para, valor, nota)
                st.toast("Pago guardado", icon=":material/check_circle:")
                st.rerun()
            except (ValueError, datos.SinPermiso) as e:
                st.error(str(e))

if not pagos.empty:
    with st.expander(f"Pagos registrados ({len(pagos)})", icon=":material/history:"):
        for _, r in pagos.sort_values("fecha", ascending=False).iterrows():
            a, b = st.columns([5, 1], vertical_alignment="center")
            with a:
                ui.aviso(f"{nom.get(r['de'], r['de'])} le pagó a {nom.get(r['para'], r['para'])}",
                         f"{r['fecha']:%d/%m/%Y} · {r['nota']}", "ok", ui.pesos(r["valor"]))
            with b, st.container(key=f"danger_pago_{r['id']}"):
                if st.button("Borrar", key=f"borrar_{r['id']}"):
                    datos.eliminar_pago(h, c["correo"], r["id"])
                    st.rerun()
