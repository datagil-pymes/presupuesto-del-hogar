"""Inicio: cómo va el mes, quién le debe a quién y los últimos gastos."""
import streamlit as st

from core import analisis, datos, reparto, sesion, ui
from core.vistas import nombre_mes, selector_mes

c = sesion.ctx()
h, nom = c["hogar"], c["nombres"]
gastos, cats = datos.gastos(h), datos.categorias(h)
pcts, pres_mes, pagos = datos.del_hogar("Porcentajes", h), datos.del_hogar("Presupuestos", h), datos.pagos(h)

cab, sel = st.columns([3, 1], vertical_alignment="bottom")
with cab:
    ui.encabezado(c["nombre_hogar"], f"Hola, {c['nombre']}. Así va la casa.")
mes = selector_mes(gastos, "mes_inicio", sel)

pv = reparto.presupuesto_vs_real(cats, pres_mes, gastos, mes)
del_mes = gastos[gastos["mes"] == mes]
mi_parte = reparto.repartir(del_mes, cats, pcts, c["correos"])
mi_parte = reparto.redondear(mi_parte.loc[mi_parte["correo"] == c["correo"], "le_toca"].sum()) if not mi_parte.empty else 0
saldos = reparto.cuadre(gastos, cats, pcts, pagos, c["correos"]).set_index("correo")["saldo"]

k1, k2, k3, k4 = ui.kpis("inicio", 4)
total_p, total_r = pv["presupuesto"].sum(), pv["real"].sum()
k1.metric(f"Gastado en {nombre_mes(mes).split()[0].lower()}", ui.pesos(total_r),
          help=f"De un presupuesto de {ui.pesos(total_p)}.")
k2.metric("Disponible del presupuesto", ui.pesos(total_p - total_r))
mezcla = analisis.participacion_por_regla(del_mes, cats, pcts, c["correos"]).get(c["correo"], {})
vig, origen = reparto.porcentajes_detalle(pcts, c["correos"], mes)
k3.metric("Tu parte del mes", ui.pesos(mi_parte),
          help=f"Tu % de {nombre_mes(mes)}: {vig.get(c['correo'], 0) * 100:g} %"
               + (f" (guardado en {nombre_mes(origen)})" if origen and origen != mes else
                  "" if origen else " (no hay % guardado: partes iguales)")
               + ". Lo que te toca: " + analisis.texto_mezcla(mezcla) + ". El detalle gasto por gasto está en "
                 "Cuentas entre nosotros.")
mio = saldos.get(c["correo"], 0)
k4.metric("Te deben" if mio > reparto.TOLERANCIA else ("Debes" if mio < -reparto.TOLERANCIA else "Tus cuentas"),
          ui.pesos(abs(mio)) if abs(mio) > reparto.TOLERANCIA else "A paz y salvo",
          help="Acumulado de todos los meses, redondeado a $50.")

izq, der = ui.lados("inicio", (1.25, 1))
with izq:
    st.markdown("##### Presupuesto por categoría")
    for _, r in pv.iterrows():
        ui.barra(r["categoria"], r["real"], r["presupuesto"], r["estado"])
    st.page_link("paginas/presupuesto.py", label="Ajustar presupuesto y porcentajes", icon=":material/tune:")

with der:
    st.markdown("##### Cuentas entre nosotros")
    trans = reparto.simplificar(saldos.to_dict())
    if not trans:
        ui.aviso("Están a paz y salvo", "Nadie le debe a nadie.", "ok")
    for de, para, v in trans:
        ui.transferencia(nom.get(de, de), nom.get(para, para), v)
    st.page_link("paginas/cuadre.py", label="Registrar un pago entre nosotros", icon=":material/handshake:")
    st.markdown("##### Últimos gastos")
    nombres_cat = cats.set_index("id")["nombre"]
    for _, g in gastos.head(5).iterrows():
        ui.aviso(g["concepto"] or nombres_cat.get(g["id_categoria"], ""),
                 f"{g['fecha']:%d/%m} · {nombres_cat.get(g['id_categoria'], 'Sin categoría')} · pagó "
                 f"{nom.get(g['pago'], g['pago'])}", "marca", ui.pesos(g["valor"]))
    if gastos.empty:
        st.caption("Todavía no hay gastos.")
    st.page_link("paginas/registrar.py", label="Registrar un gasto", icon=":material/add_circle:")
