"""El backend de Google Sheets contra una hoja falsa con la API de gspread que usa la app."""
import sys
import types

import pytest

from core import sheets


class HojaFalsa:
    def __init__(self, titulo, cols=26):
        self.title, self.g, self.col_count = titulo, [], cols

    def add_cols(self, n):
        self.col_count += n

    def get_all_values(self):
        return [list(f) for f in self.g]

    def row_values(self, n):
        return list(self.g[n - 1]) if len(self.g) >= n else []

    def col_values(self, n):
        return [f[n - 1] if len(f) >= n else "" for f in self.g]

    def update(self, range_name, values, value_input_option=None):
        if len(values[0]) > self.col_count:                     # como Google: fuera de la cuadrícula falla
            raise ValueError("exceeds grid limits")
        fila = int(range_name[1:]) - 1
        while len(self.g) <= fila:
            self.g.append([])
        self.g[fila] = [str(v) for v in values[0]]

    def append_rows(self, filas, value_input_option=None):
        self.g += [[str(v) for v in f] for f in filas]

    def delete_rows(self, n):
        del self.g[n - 1]


class LibroFalso:
    def __init__(self):
        self.h = {"Hoja 1": HojaFalsa("Hoja 1")}

    def worksheets(self):
        return list(self.h.values())

    def add_worksheet(self, titulo, rows, cols):
        self.h[titulo] = HojaFalsa(titulo, cols)
        return self.h[titulo]


@pytest.fixture
def libro(monkeypatch):
    lib = LibroFalso()
    falso = types.SimpleNamespace(service_account_from_dict=lambda cred: types.SimpleNamespace(open_by_key=lambda k: lib))
    monkeypatch.setitem(sys.modules, "gspread", falso)
    return lib


def test_crea_hojas_y_hace_crud(libro):
    s = sheets.Sheet("id", {})
    assert set(sheets.TABLAS) <= set(libro.h)
    assert libro.h["Gastos"].g[0] == sheets.TABLAS["Gastos"]
    s.agregar("Gastos", [{"id": "a", "id_hogar": "h", "fecha": "2027-01-02", "valor": 1000.0, "concepto": "x"},
                         {"id": "b", "id_hogar": "h", "fecha": "2027-01-03", "valor": 2500, "concepto": "y"}])
    df = s.leer("Gastos")
    assert list(df["id"]) == ["a", "b"] and df["valor"].tolist() == [1000, 2500]
    s.actualizar("Gastos", "b", {"valor": 3000, "concepto": "z"})
    df = s.leer("Gastos").set_index("id")
    assert df.loc["b", "valor"] == 3000 and df.loc["b", "concepto"] == "z" and df.loc["b", "fecha"] == "2027-01-03"
    s.eliminar("Gastos", ["a"])
    assert s.leer("Gastos")["id"].tolist() == ["b"]
    s.agregar("Categorias", [{"id": "c", "id_hogar": "h", "nombre": "N", "activa": False, "presupuesto": 5}])
    assert s.leer("Categorias").iloc[0]["activa"] == False   # noqa: E712  ("FALSE" en el Sheet)


def test_agrega_columnas_nuevas_sin_tocar_las_viejas(libro):
    libro.h["Pagos"] = HojaFalsa("Pagos")
    libro.h["Pagos"].g = [["id", "id_hogar", "fecha", "de", "para", "valor"], ["p1", "h", "2027-01-01", "a", "b", "5"]]
    s = sheets.Sheet("id", {})
    cab = libro.h["Pagos"].g[0]
    assert cab[:6] == ["id", "id_hogar", "fecha", "de", "para", "valor"] and "nota" in cab
    assert s.leer("Pagos").iloc[0]["valor"] == 5


def test_hoja_con_columnas_viejas_se_completa_al_escribir(libro):
    """Caso real del despliegue: la conexión en caché es de antes de agregar la columna 'mes'."""
    viejas = [c for c in sheets.TABLAS["Gastos"] if c != "mes"]
    gastos = HojaFalsa("Gastos", cols=len(viejas))
    gastos.g = [viejas, ["g1", "h", "2026-12-01", "c1", "Mercado", "1000", "a@x.com", "a@x.com", "2026-12-01 10:00:00"]]
    libro.h["Gastos"] = gastos
    s = sheets.Sheet("id", {})
    gastos.g[0] = viejas                                         # simula la caché: encabezado viejo otra vez
    s.agregar("Gastos", [{"id": "g2", "id_hogar": "h", "fecha": "2026-11-30", "valor": 2000, "mes": "2026-12"}])
    assert gastos.g[0][-1] == "mes" and gastos.col_count >= len(sheets.TABLAS["Gastos"])
    df = s.leer("Gastos").set_index("id")
    assert df.loc["g2", "mes"] == "2026-12" and df.loc["g1", "mes"] == ""
    assert "desde" in sheets._tipar("Categorias", sheets.pd.DataFrame(columns=["id", "nombre"])).columns
