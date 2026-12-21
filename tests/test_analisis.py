"""Análisis del resumen: personas, categorías y estadísticas con números que se pueden calcular a mano."""
import pandas as pd
import pytest

from core import analisis as a
from core import reparto as r

C, L = "christian@x.com", "laura@x.com"
NOMBRES = {C: "Christian", L: "Laura"}


def cats():
    return pd.DataFrame([
        {"id": "arr", "nombre": "Arriendo", "reparto": "porcentaje", "presupuesto": 1_000_000, "fijos": "",
         "activa": True, "orden": 1, "desde": "2027-01", "hasta": ""},
        {"id": "mer", "nombre": "Mercado", "reparto": "iguales", "presupuesto": 400_000, "fijos": "",
         "activa": True, "orden": 2, "desde": "2027-01", "hasta": ""},
    ])


def pcts():   # Christian 60 %, Laura 40 %
    return pd.DataFrame([{"id": "1", "id_hogar": "h", "mes": "2027-01", "correo": C, "porcentaje": 60},
                         {"id": "2", "id_hogar": "h", "mes": "2027-01", "correo": L, "porcentaje": 40}])


def gastos():
    filas = [("g1", "2027-01-02", "arr", 1_000_000, C), ("g2", "2027-01-10", "mer", 300_000, L),
             ("g3", "2027-02-02", "arr", 1_000_000, C), ("g4", "2027-02-10", "mer", 500_000, L),
             ("g5", "2027-03-02", "arr", 1_000_000, L), ("g6", "2027-03-10", "mer", 700_000, L)]
    g = pd.DataFrame([{"id": i, "fecha": pd.Timestamp(f), "id_categoria": c, "valor": v, "pago": p,
                       "concepto": f"Gasto {i}", "mes": f[:7]} for i, f, c, v, p in filas])
    return g


MESES = ["2027-01", "2027-02", "2027-03"]
SIN_PAGOS = pd.DataFrame(columns=["de", "para", "valor"])


def test_aportes_por_persona():
    t = a.aportes_por_persona(gastos(), cats(), pcts(), SIN_PAGOS, [C, L]).set_index("correo")
    # Arriendo 3.000.000 → C 1.800.000, L 1.200.000; Mercado 1.500.000 → 750.000 cada uno
    assert t.loc[C, "le_toca"] == 2_550_000 and t.loc[L, "le_toca"] == 1_950_000
    assert t.loc[C, "pago"] == 2_000_000 and t.loc[L, "pago"] == 2_500_000
    assert t.loc[C, "diferencia"] == -550_000 and t.loc[C, "saldo"] == -550_000
    assert t.loc[C, "pct_pago"] == pytest.approx(2 / 4.5) and t.loc[C, "pct_toca"] == pytest.approx(2.55 / 4.5)


def test_persona_categoria_y_persona_mes():
    pc = a.persona_categoria(gastos(), cats(), pcts(), [C, L]).set_index(["id_categoria", "correo"])
    assert pc.loc[("arr", C), "le_toca"] == 1_800_000 and pc.loc[("arr", C), "pct_toca"] == pytest.approx(0.6)
    assert pc.loc[("arr", L), "pago"] == 1_000_000 and pc.loc[("mer", C), "pago"] == 0
    assert pc.loc[("mer", L), "pct_toca"] == pytest.approx(0.5)
    pm = a.persona_mes(gastos(), cats(), pcts(), [C, L], MESES).set_index(["mes", "correo"])
    assert pm.loc[("2027-03", L), "pago"] == 1_700_000 and pm.loc[("2027-03", C), "pago"] == 0
    assert pm.loc[("2027-02", C), "le_toca"] == 600_000 + 250_000


def test_estadisticas_por_categoria():
    g, c = gastos(), cats()
    pres = pd.DataFrame(columns=["id", "mes", "id_categoria", "valor", "alcance"])
    por_mes = pd.concat([r.presupuesto_vs_real(c, pres, g, m).assign(mes=m) for m in MESES])
    t = a.estadisticas_categorias(por_mes, c).set_index("id")
    assert t.loc["mer", "total"] == 1_500_000 and t.loc["mer", "promedio"] == 500_000
    assert t.loc["mer", "minimo"] == 300_000 and t.loc["mer", "maximo"] == 700_000
    assert t.loc["mer", "tendencia"] == pytest.approx(200_000)          # +200.000 por mes
    assert t.loc["mer", "meses_pasados"] == 2                            # feb (500k) y mar (700k) > 400k
    assert t.loc["arr", "cv"] == pytest.approx(0) and t.loc["arr", "pct_total"] == pytest.approx(3 / 4.5)
    assert t.loc["mer", "usado"] == pytest.approx(1.5 / 1.2)


def test_estadisticas_mensuales_ignoran_meses_vacios_y_proyectan():
    g, c = gastos(), cats()
    pres = pd.DataFrame(columns=["id", "mes", "id_categoria", "valor", "alcance"])
    res = r.resumen_meses(c, pres, g, ["2026-12"] + MESES)     # diciembre: antes del hogar, todo en cero
    e = a.estadisticas_mensuales(res)
    assert e["n"] == 3 and e["promedio"] == pytest.approx(1_500_000)   # 1,3 M · 1,5 M · 1,7 M
    assert e["mes_max"] == "2027-03" and e["mes_min"] == "2027-01"
    assert e["tendencia"] == pytest.approx(200_000) and e["proyeccion"] == pytest.approx(1_900_000)
    assert e["mes_proyeccion"] == "2027-04" and e["dentro"] == 1 and e["con_presupuesto"] == 3      # presupuesto 1,4 M: solo enero
    assert list(e["variaciones"]["variacion"].round(4)) == [round(1.5 / 1.3 - 1, 4), round(1.7 / 1.5 - 1, 4)]


def test_movimientos_y_hallazgos():
    m = a.estadisticas_movimientos(gastos())
    assert m["n"] == 6 and m["mayor"]["valor"] == 1_000_000 and m["por_dia"]["cantidad"].sum() == 6
    g, c = gastos(), cats()
    pres = pd.DataFrame(columns=["id", "mes", "id_categoria", "valor", "alcance"])
    por_mes = pd.concat([r.presupuesto_vs_real(c, pres, g, mm).assign(mes=mm) for mm in MESES])
    h = a.hallazgos(a.aportes_por_persona(g, c, pcts(), SIN_PAGOS, [C, L]), a.estadisticas_categorias(por_mes, c),
                    a.estadisticas_mensuales(r.resumen_meses(c, pres, g, MESES)), NOMBRES,
                    lambda v: f"${v:,.0f}", lambda mm: mm)
    textos = " ".join(t for _, t in h)
    assert "Arriendo es el 67%" in textos and "Mercado se pasó del presupuesto en 2 de 3" in textos
    assert "Laura pagó $2,500,000 y le correspondían $1,950,000: puso de más $550,000" in textos
    assert "sube en promedio" in textos and "Cumplieron el presupuesto en 1 de 3" in textos


def test_todo_vacio_no_falla():
    vacio = pd.DataFrame(columns=["id", "fecha", "id_categoria", "valor", "pago", "concepto", "mes"])
    assert a.persona_categoria(vacio, cats(), pcts(), [C, L]).empty
    assert a.persona_mes(vacio, cats(), pcts(), [C, L], MESES)["pago"].sum() == 0
    assert a.estadisticas_mensuales(pd.DataFrame(columns=["mes", "presupuesto", "gastado"]))["n"] == 0
    assert a.estadisticas_movimientos(vacio)["n"] == 0
    assert a.estadisticas_categorias(pd.DataFrame(), cats()).empty


def test_detalle_gasto_por_gasto_cuadra_con_el_cuadre():
    """La misión de la app: lo que le toca a cada uno. El detalle debe sumar EXACTO el valor de cada gasto y
    coincidir con el cuadre; el % del mes se aplica a las categorías por %, y 50/50 a las de partes iguales."""
    p = pd.DataFrame([{"id": "1", "id_hogar": "h", "mes": "2027-01", "correo": C, "porcentaje": 66},
                      {"id": "2", "id_hogar": "h", "mes": "2027-01", "correo": L, "porcentaje": 34}])
    g = gastos()
    det = a.detalle_gastos(g, cats(), p, [C, L]).set_index("id")
    assert det.loc["g1", f"pct_{C}"] == pytest.approx(0.66) and det.loc["g1", "regla"] == "% del mes"
    assert det.loc["g3", "regla"] == "% del mes (heredado)" and det.loc["g3", f"pct_{C}"] == pytest.approx(0.66)
    assert det.loc["g2", f"pct_{C}"] == pytest.approx(0.5) and det.loc["g2", "regla"] == "Partes iguales"
    assert (det[f"valor_{C}"] + det[f"valor_{L}"] - det["valor"]).abs().max() < 1e-6
    cu = r.cuadre(g, cats(), p, SIN_PAGOS, [C, L]).set_index("correo")
    assert cu.loc[C, "le_toca"] == r.redondear(det[f"valor_{C}"].sum())   # 0,66 × 3 M + 0,5 × 1,5 M = 2,73 M
    assert cu.loc[C, "le_toca"] == 2_730_000
    mezcla = a.participacion_por_regla(g, cats(), p, [C, L])[C]
    assert mezcla == pytest.approx({"Según % del mes": 0.66, "Partes iguales": 0.5})
    # el % de TODO lo gastado es una mezcla (≈ 60,7 %), no el 66 % del mes: por eso confundía
    assert cu.loc[C, "le_toca"] / g["valor"].sum() == pytest.approx(2.73 / 4.5)


def test_sin_porcentaje_guardado_es_partes_iguales_y_lo_dice():
    g = gastos()
    det = a.detalle_gastos(g, cats(), pd.DataFrame(columns=["mes", "correo", "porcentaje"]), [C, L])
    assert set(det["regla"]) == {"% del mes (sin % guardado: iguales)", "Partes iguales"}
    assert (det[f"pct_{C}"] == 0.5).all()


def test_texto_de_la_mezcla():
    assert a.texto_mezcla({"Partes iguales": 0.5, "Según % del mes": 0.66}) == \
        "66 % en categorías por % del mes · 50 % en categorías de partes iguales"
    assert a.texto_mezcla({}) == "sin gastos"
