"""Datos de demostración para el modo PRESUPUESTO_DEMO=1 (sin Google). Nada de esto va al Sheet real."""
from datetime import date

from core import sheets

C, L = "christian@demo.co", "laura@demo.co"


def cargar_demo(m) -> None:
    h = "demo"
    m.agregar("Hogares", [{"id": h, "nombre": "Casa (demo)", "creado_por": C, "creado_en": "2027-01-01 08:00:00"}])
    m.agregar("Miembros", [
        {"id": "m1", "id_hogar": h, "correo": C, "nombre": "Christian", "rol": "admin", "estado": "activo",
         "agregado_en": "2027-01-01 08:00:00"},
        {"id": "m2", "id_hogar": h, "correo": L, "nombre": "Laura", "rol": "admin", "estado": "activo",
         "agregado_en": "2027-01-01 08:01:00"}])
    m.agregar("Categorias", [
        {"id": "c1", "id_hogar": h, "nombre": "Arriendo", "reparto": "porcentaje", "presupuesto": 1_050_000,
         "fijos": "", "activa": True, "orden": 1},
        {"id": "c2", "id_hogar": h, "nombre": "Mercado y aseo", "reparto": "porcentaje", "presupuesto": 1_200_000,
         "fijos": "", "activa": True, "orden": 2},
        {"id": "c3", "id_hogar": h, "nombre": "Cuota apartamento (Fideicomiso)", "reparto": "iguales",
         "presupuesto": 2_000_000, "fijos": "", "activa": True, "orden": 3},
        {"id": "c4", "id_hogar": h, "nombre": "Servicios", "reparto": "porcentaje", "presupuesto": 350_000,
         "fijos": "", "activa": True, "orden": 4}])
    m.agregar("Porcentajes", [
        {"id": "p1", "id_hogar": h, "mes": "2027-01", "correo": C, "porcentaje": 60},
        {"id": "p2", "id_hogar": h, "mes": "2027-01", "correo": L, "porcentaje": 40}])
    filas = []
    for mes in (1, 2, 3):
        filas += [
            (date(2027, mes, 2), "c1", "Arriendo", 1_050_000, C),
            (date(2027, mes, 5), "c2", "Mercado Ara", 420_000 + 30_000 * mes, L),
            (date(2027, mes, 12), "c2", "Mercado D1", 310_000, C),
            (date(2027, mes, 15), "c3", "Cuota Solera 13", 2_000_000, C),
            (date(2027, mes, 20), "c4", "Energía y gas", 190_000 + 15_000 * mes, L),
            (date(2027, mes, 24), "c2", "Aseo", 160_000 + 80_000 * (mes == 3), L),
        ]
    m.agregar("Gastos", [{"id": sheets.nuevo_id(), "id_hogar": h, "fecha": f.isoformat(), "id_categoria": c,
                          "concepto": t, "valor": v, "pago": p, "registrado_por": p,
                          "registrado_en": f.isoformat() + " 09:00:00"} for f, c, t, v, p in filas])
    m.agregar("Pagos", [{"id": "pg1", "id_hogar": h, "fecha": "2027-02-01", "de": L, "para": C, "valor": 1_200_000,
                         "nota": "Cuadre de enero", "registrado_por": L, "registrado_en": "2027-02-01 10:00:00"}])
