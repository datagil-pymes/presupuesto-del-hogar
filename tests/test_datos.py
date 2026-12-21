"""Flujo completo sobre el backend en memoria: crear hogar, invitar, gastos, pagos y permisos."""
import pandas as pd
import pytest

from core import datos, reparto, sheets


@pytest.fixture(autouse=True)
def memoria(monkeypatch):
    m = sheets.Memoria()
    monkeypatch.setattr(sheets, "base", lambda: m)
    monkeypatch.setattr(sheets, "leer", lambda t: m.leer(t))
    monkeypatch.setattr(sheets, "tocar", lambda: None)
    return m


C, L, X = "chris@x.com", "laura@x.com", "intruso@x.com"


def test_flujo_completo_y_permisos():
    h = datos.crear_hogar("Casa", C, "Christian")
    assert datos.es_admin(h, C) and len(datos.categorias(h)) == 3
    datos.invitar(h, C, "Laura@X.com ", "Laura")
    assert datos.es_miembro(h, L) and not datos.es_admin(h, L)
    assert datos.miembros(h).set_index("correo").loc[L, "estado"] == "invitado"
    datos.activar_si_invitado(L, "Laura B")
    assert datos.miembros(h).set_index("correo").loc[L, "estado"] == "activo"
    with pytest.raises(datos.SinPermiso):
        datos.invitar(h, L, "otro@x.com", "Otro")            # Laura no es admin
    with pytest.raises(ValueError):
        datos.invitar(h, C, L, "Laura")                       # repetido

    cats = datos.categorias(h).set_index("nombre")["id"]
    datos.guardar_porcentajes(h, L, "2027-01", {C: 60, L: 40})
    with pytest.raises(ValueError):
        datos.guardar_porcentajes(h, C, "2027-01", {C: 60, L: 50})
    datos.registrar_gasto(h, C, "2027-01-02", cats["Arriendo"], "Arriendo", 1_000_000, C)
    datos.registrar_gasto(h, L, "2027-01-15", cats["Cuota apartamento (Fideicomiso)"], "Cuota", 2_000_000, L)
    with pytest.raises(datos.SinPermiso):
        datos.registrar_gasto(h, X, "2027-01-02", cats["Arriendo"], "x", 10, C)   # no es miembro
    with pytest.raises(ValueError):
        datos.registrar_gasto(h, C, "2027-01-02", cats["Arriendo"], "x", 10, X)   # pagador ajeno

    g = datos.gastos(h)
    t = reparto.cuadre(g, datos.categorias(h), datos.del_hogar("Porcentajes", h), datos.pagos(h), [C, L])
    s = t.set_index("correo")["saldo"]
    # C: pagó 1.000.000, le toca 600.000 + 1.000.000 → debe 600.000
    assert s[C] == pytest.approx(-600_000) and s[L] == pytest.approx(600_000)
    datos.registrar_pago(h, C, "2027-01-31", C, L, 600_000, "cuadre")
    t = reparto.cuadre(datos.gastos(h), datos.categorias(h), datos.del_hogar("Porcentajes", h), datos.pagos(h), [C, L])
    assert t["saldo"].abs().max() < 1

    gid = g.loc[g["concepto"] == "Arriendo", "id"].iloc[0]
    datos.editar_gasto(h, L, gid, valor=1_100_000)
    assert datos.gastos(h).set_index("id").loc[gid, "valor"] == 1_100_000
    datos.eliminar_gasto(h, C, gid)
    assert gid not in datos.gastos(h)["id"].tolist()


def test_otro_hogar_no_ve_ni_toca_lo_ajeno():
    h1 = datos.crear_hogar("Casa 1", C, "Christian")
    h2 = datos.crear_hogar("Casa 2", X, "Otro")
    c1 = datos.categorias(h1)["id"].iloc[0]
    datos.registrar_gasto(h1, C, "2027-01-02", c1, "Mío", 50_000, C)
    gid = datos.gastos(h1)["id"].iloc[0]
    assert datos.gastos(h2).empty
    with pytest.raises(datos.SinPermiso):
        datos.eliminar_gasto(h2, X, gid)                     # id de otro hogar
    with pytest.raises(datos.SinPermiso):
        datos.registrar_gasto(h2, X, "2027-01-02", c1, "x", 10, X)   # categoría de otro hogar
    assert list(datos.hogares_de(C)["id"]) == [h1]


def test_categorias_y_presupuesto_del_mes():
    h = datos.crear_hogar("Casa", C, "Christian")
    cats = datos.categorias(h)
    nueva = pd.concat([cats[["id", "nombre", "reparto", "presupuesto", "activa", "fijos"]],
                       pd.DataFrame([{"id": None, "nombre": "Internet", "reparto": "fijo", "presupuesto": 90_000,
                                      "activa": True, "fijos": ""}])], ignore_index=True)
    nueva.loc[nueva["nombre"] == "Mercado y aseo", "activa"] = False
    datos.guardar_categorias(h, C, nueva)
    c2 = datos.categorias(h)
    assert len(c2) == 4 and not c2.set_index("nombre").loc["Mercado y aseo", "activa"]
    iid = c2.set_index("nombre").loc["Internet", "id"]
    datos.guardar_fijos(h, C, iid, {C: 0.7, L: 0.3})
    assert reparto.leer_fijos(datos.categorias(h).set_index("id").loc[iid, "fijos"], [C, L])[C] == pytest.approx(0.7)
    arr = c2.set_index("nombre").loc["Arriendo", "id"]
    datos.guardar_presupuesto_mes(h, C, "2027-02", {arr: 1_100_000, iid: 90_000})
    p = datos.del_hogar("Presupuestos", h)
    assert len(p) == 1 and p.iloc[0]["valor"] == 1_100_000          # el igual al de siempre no se guarda


def test_crear_editar_mover_y_desactivar_categoria():
    h = datos.crear_hogar("Casa", C, "Christian")
    datos.invitar(h, C, L, "Laura", "miembro")
    nueva = datos.guardar_categoria(h, C, None, "Internet", "fijo", 90_000, fijos={C: 0.6, L: 0.4})
    cats = datos.categorias(h)
    assert cats["id"].tolist()[-1] == nueva
    assert reparto.leer_fijos(cats.set_index("id").loc[nueva, "fijos"], [C, L])[L] == pytest.approx(0.4)

    with pytest.raises(ValueError):                                   # nombre repetido
        datos.guardar_categoria(h, C, None, "internet", "iguales", 0)
    with pytest.raises(ValueError):                                   # fijos que no suman 100 %
        datos.guardar_categoria(h, C, nueva, "Internet", "fijo", 0, fijos={C: 0.5, L: 0.2})
    with pytest.raises(datos.SinPermiso):                             # un miembro no administra
        datos.guardar_categoria(h, L, None, "Gas", "iguales", 0)

    datos.guardar_categoria(h, C, nueva, "Internet y TV", "iguales", 120_000)
    r = datos.categorias(h).set_index("id").loc[nueva]
    assert r["nombre"] == "Internet y TV" and r["reparto"] == "iguales"
    pres = datos.del_hogar("Presupuestos", h)
    hoy = datos.mes_actual()
    assert reparto.presupuesto_categoria(r.to_dict() | {"id": nueva}, pres, hoy) == 120_000

    datos.mover_categoria(h, C, nueva, -1)
    assert datos.categorias(h)["id"].tolist()[-2] == nueva
    datos.mover_categoria(h, C, datos.categorias(h)["id"].iloc[0], -1)   # el primero no sube más: no falla

    datos.activar_categoria(h, C, nueva, False)
    assert nueva not in datos.categorias(h, solo_activas=True)["id"].tolist()


# ---------------------------------------------------------------- mes del gasto, vigencia y presupuesto por mes
def _hogar_con_laura():
    h = datos.crear_hogar("Casa", C, "Christian")
    datos.invitar(h, C, L, "Laura", "miembro")
    # Las pruebas usan meses de 2026-2027: que las categorías iniciales existan desde antes.
    for cid in datos.categorias(h)["id"]:
        sheets.base().actualizar("Categorias", cid, {"desde": "2026-01"})
    cats = datos.categorias(h).set_index("nombre")["id"]
    return h, cats


def test_gasto_con_mes_distinto_a_la_fecha_cuenta_en_su_mes():
    h, cats = _hogar_con_laura()
    cuota = cats["Cuota apartamento (Fideicomiso)"]
    datos.registrar_gasto(h, C, "2026-11-30", cuota, "Cuota de diciembre", 2_000_000, C, mes="2026-12")
    datos.registrar_gasto(h, C, "2026-11-10", cuota, "Cuota de noviembre", 2_000_000, C)   # sin mes: el de la fecha
    g = datos.gastos(h).set_index("concepto")
    assert g.loc["Cuota de diciembre", "mes"] == "2026-12" and g.loc["Cuota de noviembre", "mes"] == "2026-11"
    cats_df, pres = datos.categorias(h), datos.del_hogar("Presupuestos", h)
    dic = reparto.presupuesto_vs_real(cats_df, pres, datos.gastos(h), "2026-12").set_index("id")
    nov = reparto.presupuesto_vs_real(cats_df, pres, datos.gastos(h), "2026-11").set_index("id")
    assert dic.loc[cuota, "real"] == 2_000_000 and nov.loc[cuota, "real"] == 2_000_000
    gid = g.loc["Cuota de noviembre", "id"]
    datos.editar_gasto(h, C, gid, mes="2026-10")
    assert datos.gastos(h).set_index("id").loc[gid, "mes"] == "2026-10"
    with pytest.raises(ValueError):
        datos.registrar_gasto(h, C, "2026-11-30", cuota, "x", 1, C, mes="diciembre")


def test_categoria_nueva_no_aparece_en_meses_anteriores():
    h, _ = _hogar_con_laura()
    nueva = datos.guardar_categoria(h, C, None, "Mascotas", "iguales", 200_000, desde="2027-03")
    cats_df, pres, g = datos.categorias(h), datos.del_hogar("Presupuestos", h), datos.gastos(h)
    ids_feb = reparto.presupuesto_vs_real(cats_df, pres, g, "2027-02")["id"].tolist()
    mar = reparto.presupuesto_vs_real(cats_df, pres, g, "2027-03").set_index("id")
    assert nueva not in ids_feb and mar.loc[nueva, "presupuesto"] == 200_000
    # un gasto asignado a febrero sí la hace aparecer en febrero (para no esconder plata gastada)
    datos.registrar_gasto(h, C, "2027-02-10", nueva, "Vacuna", 80_000, C)
    feb = reparto.presupuesto_vs_real(cats_df, pres, datos.gastos(h), "2027-02").set_index("id")
    assert feb.loc[nueva, "real"] == 80_000 and feb.loc[nueva, "presupuesto"] == 0


def test_cambiar_presupuesto_no_altera_meses_anteriores():
    h, cats = _hogar_con_laura()
    arr = cats["Arriendo"]
    cats_df = lambda: datos.categorias(h)
    val = lambda m: reparto.presupuesto_mes(cats_df(), datos.del_hogar("Presupuestos", h), m)[arr]
    datos.guardar_presupuesto(h, C, "2027-03", {arr: 1_100_000}, "desde")       # sube desde marzo
    assert val("2027-02") == 1_050_000 and val("2027-03") == 1_100_000 and val("2027-08") == 1_100_000
    datos.guardar_presupuesto(h, C, "2027-05", {arr: 900_000}, "mes")           # solo mayo
    assert val("2027-04") == 1_100_000 and val("2027-05") == 900_000 and val("2027-06") == 1_100_000
    datos.guardar_presupuesto(h, C, "2027-07", {arr: 1_200_000}, "desde")       # otro cambio después
    assert val("2027-03") == 1_100_000 and val("2027-07") == 1_200_000
    datos.guardar_presupuesto(h, C, "2027-03", {arr: 1_150_000}, "desde")       # corregir marzo no pisa julio
    assert val("2027-02") == 1_050_000 and val("2027-04") == 1_150_000 and val("2027-07") == 1_200_000
    antes = len(datos.del_hogar("Presupuestos", h))
    datos.guardar_presupuesto(h, C, "2027-04", {arr: 1_150_000}, "desde")       # igual al que ya tenía: nada
    assert len(datos.del_hogar("Presupuestos", h)) == antes


def test_editar_presupuesto_de_categoria_y_desactivar_conservan_el_pasado():
    h, cats = _hogar_con_laura()
    merc = cats["Mercado y aseo"]
    datos.guardar_categoria(h, C, merc, "Mercado y aseo", "porcentaje", 1_500_000, mes_cambio="2027-04")
    m = lambda mes: reparto.presupuesto_mes(datos.categorias(h), datos.del_hogar("Presupuestos", h), mes)
    assert m("2027-03")[merc] == 1_200_000 and m("2027-04")[merc] == 1_500_000
    hoy = datos.mes_actual()
    merc = datos.guardar_categoria(h, C, None, "Gas", "iguales", 90_000, desde=reparto.sumar_meses(hoy, -6))
    datos.activar_categoria(h, C, merc, False)
    assert merc not in m(hoy).index                                   # ya no existe este mes
    assert merc in m(reparto.sumar_meses(hoy, -1)).index              # el mes pasado la conserva
    datos.activar_categoria(h, C, merc, True)
    assert merc in m(hoy).index


def test_resumen_por_rango_de_meses():
    h, cats = _hogar_con_laura()
    arr = cats["Arriendo"]
    datos.registrar_gasto(h, C, "2027-01-02", arr, "Arriendo enero", 1_050_000, C)
    datos.registrar_gasto(h, C, "2027-01-31", arr, "Arriendo febrero", 1_050_000, C, mes="2027-02")
    datos.guardar_presupuesto(h, C, "2027-02", {arr: 1_100_000}, "desde")
    t = reparto.resumen_meses(datos.categorias(h), datos.del_hogar("Presupuestos", h), datos.gastos(h),
                              reparto.rango_meses("2027-01", "2027-03")).set_index("mes")
    base = 1_200_000 + 2_000_000                                     # mercado + cuota (sin cambios)
    assert t.loc["2027-01", "presupuesto"] == 1_050_000 + base and t.loc["2027-01", "gastado"] == 1_050_000
    assert t.loc["2027-02", "presupuesto"] == 1_100_000 + base and t.loc["2027-02", "gastado"] == 1_050_000
    assert t.loc["2027-03", "gastado"] == 0


def test_categorias_antiguas_sin_desde_existen_desde_que_se_creo_el_hogar():
    h = datos.crear_hogar("Casa", C, "Christian")
    for cid in datos.categorias(h)["id"]:
        sheets.base().actualizar("Categorias", cid, {"desde": ""})          # como quedaron los datos viejos
    sheets.base().actualizar("Hogares", h, {"creado_en": "2026-12-15 10:00:00"})
    cats = datos.categorias(h)
    assert set(cats["desde"]) == {"2026-12"}
    assert reparto.presupuesto_mes(cats, datos.del_hogar("Presupuestos", h), "2026-11").empty
    assert len(reparto.presupuesto_mes(cats, datos.del_hogar("Presupuestos", h), "2026-12")) == 3


def test_porcentajes_desde_un_mes_reemplazan_los_siguientes():
    """El caso reportado: 60 % guardado en enero y luego 66 % en diciembre; enero seguía en 60 %."""
    h, _ = _hogar_con_laura()
    pct = lambda m: reparto.porcentajes_detalle(datos.del_hogar("Porcentajes", h), [C, L], m)
    datos.guardar_porcentajes(h, C, "2027-01", {C: 60, L: 40}, "mes")
    datos.guardar_porcentajes(h, C, "2026-12", {C: 66, L: 34}, "mes")       # solo diciembre: enero sigue en 60
    assert pct("2026-12")[0][C] == pytest.approx(0.66) and pct("2027-01")[0][C] == pytest.approx(0.60)
    datos.guardar_porcentajes(h, C, "2026-12", {C: 66, L: 34}, "desde")     # diciembre en adelante
    assert pct("2027-01")[0][C] == pytest.approx(0.66) and pct("2027-06") == (pytest.approx({C: 0.66, L: 0.34}), "2026-12")
    assert pct("2026-11") == (pytest.approx({C: 0.5, L: 0.5}), None)          # antes: partes iguales, sin origen


def test_porcentajes_solo_un_mes_y_borrar():
    h, _ = _hogar_con_laura()
    pct = lambda m: reparto.porcentajes_detalle(datos.del_hogar("Porcentajes", h), [C, L], m)[0][C]
    datos.guardar_porcentajes(h, C, "2027-01", {C: 66, L: 34})               # por defecto: desde
    datos.guardar_porcentajes(h, C, "2027-03", {C: 50, L: 50}, "mes")       # solo marzo
    assert pct("2027-02") == pytest.approx(0.66) and pct("2027-03") == pytest.approx(0.5)
    assert pct("2027-04") == pytest.approx(0.66) and pct("2027-09") == pytest.approx(0.66)
    datos.eliminar_porcentajes(h, C, "2027-03")                             # marzo vuelve a heredar enero
    assert pct("2027-03") == pytest.approx(0.66)
    with pytest.raises(ValueError):
        datos.guardar_porcentajes(h, C, "2027-05", {C: 70, L: 20})
