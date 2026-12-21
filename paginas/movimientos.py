"""Movimientos: todos los gastos del mes, con edición y borrado, y los pagos entre miembros."""
import pandas as pd
import streamlit as st

from core import datos, sesion, ui
from core.vistas import selector_mes

c = sesion.ctx()
h, nom = c["hogar"], c["nombres"]
gastos, cats = datos.gastos(h), datos.categorias(h)
nombres_cat = cats.set_index("id")["nombre"]

cab, sel = st.columns([3, 1], vertical_alignment="bottom")
with cab:
    ui.encabezado("Movimientos", "Toca una fila para editarla o borrarla")
mes = selector_mes(gastos, "mes_mov", sel)

f1, f2 = st.columns(2)
fil_cat = f1.multiselect("Categoría", cats["id"].tolist(), format_func=lambda i: nombres_cat.get(i, i))
fil_per = f2.multiselect("Pagó", c["correos"], format_func=lambda x: nom.get(x, x))
v = gastos[gastos["fecha"].dt.strftime("%Y-%m") == mes]
if fil_cat:
    v = v[v["id_categoria"].isin(fil_cat)]
if fil_per:
    v = v[v["pago"].isin(fil_per)]
vista = pd.DataFrame({"Fecha": v["fecha"], "Categoría": v["id_categoria"].map(nombres_cat),
                      "Concepto": v["concepto"], "Valor": v["valor"], "Pagó": v["pago"].map(nom)})
st.caption(f"{len(v)} gastos · {ui.pesos(v['valor'].sum())}")
sel_fila = st.dataframe(vista, width="stretch", hide_index=True, on_select="rerun", selection_mode="single-row",
                        key="tabla_gastos",
                        column_config={"Fecha": st.column_config.DateColumn(format="DD/MM/YYYY"),
                                       "Valor": st.column_config.NumberColumn("Valor ($)", format="localized")})

filas = sel_fila.selection.rows if sel_fila else []
if filas:
    g = v.iloc[filas[0]]
    with ui.tarjeta("editar"):
        st.markdown(f"##### Editar: {g['concepto'] or nombres_cat.get(g['id_categoria'], '')}")
        with st.form("editar_gasto"):
            activas = datos.categorias(h, solo_activas=True)["id"].tolist()
            opciones = activas if g["id_categoria"] in activas else [g["id_categoria"]] + activas
            a, b = st.columns(2)
            id_cat = a.selectbox("Categoría", opciones, index=opciones.index(g["id_categoria"]),
                                 format_func=lambda i: nombres_cat.get(i, i))
            fecha = b.date_input("Fecha", g["fecha"].date(), format="DD/MM/YYYY")
            concepto = st.text_input("Concepto", g["concepto"])
            a, b = st.columns(2)
            valor = a.number_input("Valor ($)", min_value=0, step=1000, value=int(g["valor"]))
            pago = b.selectbox("Pagó", c["correos"], index=c["correos"].index(g["pago"]) if g["pago"] in c["correos"] else 0,
                               format_func=lambda x: nom.get(x, x))
            if st.form_submit_button("Guardar cambios", type="primary"):
                try:
                    datos.editar_gasto(h, c["correo"], g["id"], id_categoria=id_cat, fecha=fecha, concepto=concepto,
                                       valor=valor, pago=pago)
                    st.toast("Gasto actualizado", icon=":material/check_circle:")
                    st.rerun()
                except (ValueError, datos.SinPermiso) as e:
                    st.error(str(e))
        with st.container(key="danger_borrar"):
            seguro = st.checkbox("Sí, quiero borrar este gasto")
            if st.button("Borrar gasto", disabled=not seguro, icon=":material/delete:"):
                datos.eliminar_gasto(h, c["correo"], g["id"])
                st.toast("Gasto borrado")
                st.rerun()

p = datos.pagos(h)
p = p[p["fecha"].dt.strftime("%Y-%m") == mes] if not p.empty else p
if not p.empty:
    st.markdown("##### Pagos entre ustedes este mes")
    for _, r in p.iterrows():
        ui.aviso(f"{nom.get(r['de'], r['de'])} le pagó a {nom.get(r['para'], r['para'])}",
                 f"{r['fecha']:%d/%m/%Y} · {r['nota']}", "ok", ui.pesos(r["valor"]))
