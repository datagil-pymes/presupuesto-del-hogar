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
    actual = reparto.porcentajes_mes(pcts, c["correos"], mes)
    guardado = not pcts[pcts["mes"] == mes].empty
    st.markdown(f"##### Aporte de cada uno en {nombre_mes(mes)}")
    st.caption("Se usa en las categorías 'Según % del mes'. " + (
        "Este mes ya tiene porcentajes propios." if guardado else
        "Este mes aún no tiene porcentajes: se usan los del último mes guardado (o partes iguales)."))
    with st.form("pcts"):
        cols = st.columns(len(c["correos"]))
        nuevos = {}
        for col, correo in zip(cols, c["correos"]):
            nuevos[correo] = col.number_input(nom.get(correo, correo), 0.0, 100.0, round(actual[correo] * 100, 1),
                                              1.0, format="%.1f", key=f"pct_{mes}_{correo}")
        st.caption(f"Suman {sum(nuevos.values()):g} % (deben sumar 100 %).")
        if st.form_submit_button("Guardar porcentajes del mes", type="primary"):
            try:
                datos.guardar_porcentajes(h, c["correo"], mes, nuevos)
                st.toast("Porcentajes guardados", icon=":material/check_circle:")
                st.rerun()
            except (ValueError, datos.SinPermiso) as e:
                st.error(str(e))
    otros = cats[cats["activa"] & (cats["reparto"] != "porcentaje")]
    for _, r in otros.iterrows():
        f = reparto.fracciones(r, c["correos"], pcts, mes)
        st.caption(f"{r['nombre']}: {reparto.REPARTOS[r['reparto']].lower()} — "
                   + ", ".join(f"{nom.get(k, k)} {v * 100:.0f} %" for k, v in f.items()))

with t_pres:
    st.caption("Cambia el presupuesto solo para este mes. El de siempre se cambia en Miembros y categorías.")
    tabla = pd.DataFrame({"id": pv["id"], "Categoría": pv["categoria"], "Presupuesto": pv["presupuesto"]})
    edit = st.data_editor(tabla, hide_index=True, width="stretch", disabled=["id", "Categoría"],
                          column_config={"id": None, "Presupuesto": st.column_config.NumberColumn(
                              f"Presupuesto {nombre_mes(mes)} ($)", min_value=0, step=10000, format="localized")},
                          key=f"pres_{mes}")
    if st.button("Guardar presupuesto del mes", type="primary"):
        datos.guardar_presupuesto_mes(h, c["correo"], mes, dict(zip(edit["id"], edit["Presupuesto"])))
        st.toast("Presupuesto del mes guardado", icon=":material/check_circle:")
        st.rerun()
