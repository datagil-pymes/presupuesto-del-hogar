"""Cuentas entre nosotros: quién pagó, cuánto le tocaba, quién le debe a quién y pagos entre miembros."""
from datetime import date

import streamlit as st

import pandas as pd

from core import analisis, datos, reparto, sesion, ui
from core.vistas import nombre_mes

c = sesion.ctx()
h, nom = c["hogar"], c["nombres"]
gastos, cats = datos.gastos(h), datos.categorias(h)
pcts, pagos = datos.del_hogar("Porcentajes", h), datos.pagos(h)

cab, sel = st.columns([2.6, 1.4], vertical_alignment="bottom")
with cab:
    ui.encabezado("Cuentas entre nosotros", "Lo que pagó cada uno contra lo que le tocaba")
meses = sorted(gastos["mes"].unique(), reverse=True) if not gastos.empty else []
periodo = sel.selectbox("Periodo", ["todo"] + meses, format_func=lambda m: "Todo (para saldar)" if m == "todo"
                        else nombre_mes(m))

g, p = gastos, pagos
if periodo != "todo":
    g = gastos[gastos["mes"] == periodo]
    p = pagos[pagos["fecha"].dt.strftime("%Y-%m") == periodo] if not pagos.empty else pagos
t = reparto.cuadre(g, cats, pcts, p, c["correos"])

izq, der = ui.lados("cuadre", (1.15, 1))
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

# ---------------------------------------------------------------- auditoría del cálculo
with st.expander("Cómo se calculó: gasto por gasto", icon=":material/calculate:", expanded=False):
    det = analisis.detalle_gastos(g, cats, pcts, c["correos"])
    if det.empty:
        st.caption("No hay gastos en este periodo.")
    else:
        mezcla = analisis.participacion_por_regla(g, cats, pcts, c["correos"])
        st.caption("Cada gasto se reparte según la regla de su categoría: **% del mes** (el % de cada uno guardado "
                   "para el mes al que corresponde el gasto), **partes iguales** o **% fijo**. Las partes suman "
                   "exactamente el valor del gasto; el total de cada uno se redondea a $50 al final.")
        for k in c["correos"]:
            st.markdown(f"- **{nom.get(k, k)}**: {analisis.texto_mezcla(mezcla.get(k, {}))}")
        tabla = pd.DataFrame({"Fecha": det["fecha"].dt.strftime("%d/%m/%Y"), "Mes": det["mes"].map(nombre_mes),
                              "Concepto": det["concepto"], "Categoría": det["categoria"],
                              "Valor": det["valor"].map(ui.pesos), "Regla": det["regla"]})
        for k in c["correos"]:
            tabla[nom.get(k, k)] = [f"{p * 100:g} % · {ui.pesos(v)}" for p, v in zip(det[f"pct_{k}"], det[f"valor_{k}"])]
        total = {"Fecha": "TOTAL", "Mes": "", "Concepto": "", "Categoría": "", "Valor": ui.pesos(det["valor"].sum()),
                 "Regla": ""}
        total.update({nom.get(k, k): f"{ui.pesos(reparto.redondear(det[f'valor_{k}'].sum()))} "
                                      f"({det[f'valor_{k}'].sum() / det['valor'].sum():.1%} de todo)"
                      for k in c["correos"]})
        tabla = pd.concat([tabla, pd.DataFrame([total])], ignore_index=True)
        st.dataframe(tabla.style.apply(lambda f: ["font-weight: 800; background-color: rgba(14,42,110,.06)"
                                                  if f["Fecha"] == "TOTAL" else "" for _ in f], axis=1),
                     hide_index=True, width="stretch", height=min(36 * (len(tabla) + 1) + 4, 520))
        st.caption("El total de cada persona es el mismo 'le tocaba' de arriba. El % 'de todo' mezcla las "
                   "categorías por % del mes con las de partes iguales; por eso no es igual al % del mes.")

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
