import pandas as pd
import pytest

from core import reparto as r

C, L, A = "christian@x.com", "laura@x.com", "ana@x.com"


def cats():
    return pd.DataFrame([
        {"id": "arr", "nombre": "Arriendo", "reparto": "porcentaje", "presupuesto": 1_050_000, "fijos": "", "activa": True, "orden": 1},
        {"id": "fid", "nombre": "Fideicomiso", "reparto": "iguales", "presupuesto": 2_000_000, "fijos": "", "activa": True, "orden": 2},
        {"id": "int", "nombre": "Internet", "reparto": "fijo", "presupuesto": 100_000, "fijos": f"{C}:0.7;{L}:0.3", "activa": True, "orden": 3},
        {"id": "old", "nombre": "Vieja", "reparto": "porcentaje", "presupuesto": 5, "fijos": "", "activa": False, "orden": 9},
    ])


def pcts():
    return pd.DataFrame([{"id": "1", "id_hogar": "h", "mes": "2027-01", "correo": C, "porcentaje": 60},
                         {"id": "2", "id_hogar": "h", "mes": "2027-01", "correo": L, "porcentaje": 40}])


def gasto(id_, fecha, cat, valor, pago):
    return {"id": id_, "fecha": fecha, "id_categoria": cat, "valor": valor, "pago": pago}


def test_porcentajes_del_mes_heredan_y_caen_a_iguales():
    p = pcts()
    assert r.porcentajes_mes(p, [C, L], "2027-01") == pytest.approx({C: 0.6, L: 0.4})
    assert r.porcentajes_mes(p, [C, L], "2027-03") == pytest.approx({C: 0.6, L: 0.4})   # hereda enero
    assert r.porcentajes_mes(p, [C, L], "2026-12") == pytest.approx({C: 0.5, L: 0.5})   # antes: iguales
    assert r.porcentajes_mes(p, [C, L, A], "2027-01") == pytest.approx({C: 0.6, L: 0.4, A: 0})


def test_reparto_por_tipo_de_categoria():
    g = pd.DataFrame([gasto("g1", "2027-01-02", "arr", 1_000_000, C), gasto("g2", "2027-01-10", "fid", 2_000_000, C),
                      gasto("g3", "2027-01-12", "int", 100_000, L)])
    t = r.repartir(g, cats(), pcts(), [C, L]).groupby(["id", "correo"])["le_toca"].sum()
    assert t[("g1", C)] == pytest.approx(600_000) and t[("g1", L)] == pytest.approx(400_000)
    assert t[("g2", C)] == pytest.approx(1_000_000) and t[("g2", L)] == pytest.approx(1_000_000)
    assert t[("g3", C)] == pytest.approx(70_000) and t[("g3", L)] == pytest.approx(30_000)


def test_cuadre_y_pago_entre_miembros():
    g = pd.DataFrame([gasto("g1", "2027-01-02", "arr", 1_000_000, C), gasto("g2", "2027-01-05", "fid", 2_000_000, C),
                      gasto("g3", "2027-01-08", "arr", 300_000, L)])
    sin_pagos = pd.DataFrame(columns=["de", "para", "valor"])
    t = r.cuadre(g, cats(), pcts(), sin_pagos, [C, L]).set_index("correo")
    # Christian pagó 3.000.000 y le tocaba 600.000 + 1.000.000 + 180.000 = 1.780.000 → le deben 1.220.000
    assert t.loc[C, "saldo"] == pytest.approx(1_220_000)
    assert t.loc[L, "saldo"] == pytest.approx(-1_220_000)
    assert r.simplificar(t["saldo"].to_dict()) == [(L, C, 1_220_000)]
    pagos = pd.DataFrame([{"de": L, "para": C, "valor": 1_220_000}])
    t2 = r.cuadre(g, cats(), pcts(), pagos, [C, L]).set_index("correo")
    assert t2["saldo"].abs().max() < 1 and r.simplificar(t2["saldo"].to_dict()) == []


def test_simplificar_tres_personas():
    out = r.simplificar({C: 300, L: -100, A: -200})
    assert sorted(out) == sorted([(A, C, 200), (L, C, 100)])
    assert sum(v for *_, v in out) == 300


def test_presupuesto_vs_real_con_cambio_del_mes():
    g = pd.DataFrame([gasto("g1", "2027-02-02", "arr", 1_050_000, C), gasto("g2", "2027-02-03", "int", 90_000, L),
                      gasto("g3", "2027-03-01", "arr", 1_050_000, C)])
    cambios = pd.DataFrame([{"id": "x", "id_hogar": "h", "mes": "2027-02", "id_categoria": "int", "valor": 80_000}])
    t = r.presupuesto_vs_real(cats(), cambios, g, "2027-02").set_index("categoria")
    assert list(t.index) == ["Arriendo", "Fideicomiso", "Internet"]           # sin la inactiva
    assert t.loc["Arriendo", "estado"] == "Completo"
    assert t.loc["Internet", "presupuesto"] == 80_000 and t.loc["Internet", "estado"] == "Pasado"
    assert t.loc["Fideicomiso", "estado"] == "Bien" and t.loc["Fideicomiso", "real"] == 0


def test_fijos_ida_y_vuelta():
    texto = r.escribir_fijos({C: 0.7, L: 0.3})
    assert r.leer_fijos(texto, [C, L]) == pytest.approx({C: 0.7, L: 0.3})
    assert r.leer_fijos("", [C, L]) == pytest.approx({C: 0.5, L: 0.5})


def test_redondeo_a_pesos_colombianos():
    assert r.redondear(142_444) == 142_450 and r.redondear(142_424) == 142_400
    assert r.redondear(142_425) == 142_450 and r.redondear(-142_444) == -142_450 and r.redondear(0) == 0
    # saldos que suman cero siguen sumando cero después de redondear (tres personas)
    s = r.redondear_saldos(pd.Series({C: 100_010.0, L: -33_336.67, A: -66_673.33}))
    assert s.sum() == 0 and all(v % 50 == 0 for v in s)


def test_cuadre_con_porcentajes_raros_queda_en_multiplos_de_50_y_se_salda():
    p = pd.DataFrame([{"id": "1", "id_hogar": "h", "mes": "2027-01", "correo": C, "porcentaje": 57.3},
                      {"id": "2", "id_hogar": "h", "mes": "2027-01", "correo": L, "porcentaje": 42.7}])
    g = pd.DataFrame([gasto("g1", "2027-01-02", "arr", 333_333, C)])
    sin = pd.DataFrame(columns=["de", "para", "valor"])
    t = r.cuadre(g, cats(), p, sin, [C, L]).set_index("correo")
    assert t.loc[L, "saldo"] == -142_350 and t.loc[C, "saldo"] == 142_350      # 333.333 × 42,7 % = 142.333,2
    assert t.loc[L, "le_toca"] % 50 == 0
    (de, para, v), = r.simplificar(t["saldo"].to_dict())
    assert (de, para, v) == (L, C, 142_350)
    pagado = r.cuadre(g, cats(), p, pd.DataFrame([{"de": L, "para": C, "valor": v}]), [C, L])
    assert (pagado["saldo"] == 0).all() and r.simplificar(pagado.set_index("correo")["saldo"].to_dict()) == []


def test_mes_sin_categorias_ni_gastos_no_falla():
    """Meses antes de crear el hogar: tablas vacías (con pandas 3 las columnas de texto son de otro tipo)."""
    c = cats().assign(desde="2027-01", hasta="")
    vacio = pd.DataFrame(columns=["id", "fecha", "id_categoria", "valor", "pago", "mes"])
    pres = pd.DataFrame(columns=["id", "mes", "id_categoria", "valor", "alcance"])
    t = r.presupuesto_vs_real(c, pres, vacio, "2026-05")
    assert t.empty
    res = r.resumen_meses(c, pres, vacio, ["2026-11", "2026-12", "2027-01"])
    assert list(res["presupuesto"]) == [0, 0, 3_150_000] and res["gastado"].sum() == 0
    cu = r.cuadre(vacio, c, pcts(), pd.DataFrame(columns=["de", "para", "valor"]), [C, L])
    assert (cu["saldo"] == 0).all()
