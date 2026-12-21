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
    assert r["nombre"] == "Internet y TV" and r["reparto"] == "iguales" and r["presupuesto"] == 120_000

    datos.mover_categoria(h, C, nueva, -1)
    assert datos.categorias(h)["id"].tolist()[-2] == nueva
    datos.mover_categoria(h, C, datos.categorias(h)["id"].iloc[0], -1)   # el primero no sube más: no falla

    datos.activar_categoria(h, C, nueva, False)
    assert nueva not in datos.categorias(h, solo_activas=True)["id"].tolist()
