"""Almacenamiento: Google Sheet central (producción) o memoria (pruebas y demo).

Cada tabla es una hoja con encabezados en la fila 1. Todas las filas de datos llevan `id_hogar`,
salvo Hogares. La app nunca confía en el orden de las filas: busca siempre por id.
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime

import pandas as pd
import streamlit as st

TABLAS = {
    "Hogares": ["id", "nombre", "creado_por", "creado_en"],
    "Miembros": ["id", "id_hogar", "correo", "nombre", "rol", "estado", "agregado_en"],
    "Categorias": ["id", "id_hogar", "nombre", "reparto", "presupuesto", "fijos", "activa", "orden", "desde",
                   "hasta"],
    "Porcentajes": ["id", "id_hogar", "mes", "correo", "porcentaje"],
    "Presupuestos": ["id", "id_hogar", "mes", "id_categoria", "valor", "alcance"],
    "Gastos": ["id", "id_hogar", "fecha", "id_categoria", "concepto", "valor", "pago", "registrado_por",
               "registrado_en", "mes"],
    "Pagos": ["id", "id_hogar", "fecha", "de", "para", "valor", "nota", "registrado_por", "registrado_en"],
}
NUMERICAS = {"presupuesto", "valor", "porcentaje", "orden"}


def nuevo_id() -> str:
    return uuid.uuid4().hex[:10]


def ahora() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _tipar(tabla: str, df: pd.DataFrame) -> pd.DataFrame:
    for c in TABLAS[tabla]:
        if c not in df:
            df[c] = ""
    df = df[TABLAS[tabla]].copy()
    for c in NUMERICAS & set(df.columns):
        df[c] = pd.to_numeric(df[c].astype(str).str.replace(",", ".", regex=False), errors="coerce").fillna(0)
    if "activa" in df:
        df["activa"] = df["activa"].map(lambda v: str(v).strip().upper() not in ("FALSE", "0", "NO", "FALSO"))
    return df


class Memoria:
    """Backend en memoria con la misma interfaz que el Sheet (pruebas y modo demo)."""

    def __init__(self):
        self.datos = {t: pd.DataFrame(columns=c) for t, c in TABLAS.items()}

    def leer(self, tabla: str) -> pd.DataFrame:
        return _tipar(tabla, self.datos[tabla].copy())

    def agregar(self, tabla: str, filas: list[dict]) -> None:
        self.datos[tabla] = pd.concat([self.datos[tabla], pd.DataFrame(filas)], ignore_index=True)

    def actualizar(self, tabla: str, id_: str, cambios: dict) -> None:
        df = self.datos[tabla]
        for k, v in cambios.items():
            df.loc[df["id"] == id_, k] = v

    def eliminar(self, tabla: str, ids: list[str]) -> None:
        self.datos[tabla] = self.datos[tabla][~self.datos[tabla]["id"].isin(ids)].reset_index(drop=True)


class Sheet:
    """Google Sheet central, compartido como Editor con la cuenta de servicio de Datágil."""

    def __init__(self, sheet_id: str, credenciales: dict):
        import gspread
        self.libro = gspread.service_account_from_dict(credenciales).open_by_key(sheet_id)
        existentes = {h.title: h for h in self.libro.worksheets()}
        self.hojas = {}
        for tabla, cols in TABLAS.items():
            h = existentes.get(tabla) or self.libro.add_worksheet(tabla, rows=200, cols=len(cols))
            self.hojas[tabla] = h
            self._asegurar_columnas(tabla)

    def _asegurar_columnas(self, tabla: str) -> list[str]:
        """Deja en la fila 1 todas las columnas de TABLAS: las nuevas van al final, sin tocar las existentes.

        Se llama al conectar y antes de cada escritura: la conexión vive en caché (st.cache_resource) y
        puede venir de una versión anterior del código, cuando esas columnas no existían.
        """
        h, cols = self.hojas[tabla], TABLAS[tabla]
        cab = h.row_values(1)
        faltan = [c for c in cols if c not in cab]
        if faltan:
            nueva = cab + faltan
            if h.col_count < len(nueva):            # la cuadrícula de la hoja también debe crecer
                h.add_cols(len(nueva) - h.col_count)
            h.update(range_name="A1", values=[nueva])
            cab = nueva
        return cab

    def leer(self, tabla: str) -> pd.DataFrame:
        valores = self.hojas[tabla].get_all_values()
        if len(valores) < 2:
            return _tipar(tabla, pd.DataFrame(columns=TABLAS[tabla]))
        cab = valores[0]
        filas = [(f + [""] * len(cab))[:len(cab)] for f in valores[1:]]   # filas cortas: celdas vacías al final
        return _tipar(tabla, pd.DataFrame(filas, columns=cab))

    def _columnas(self, tabla):
        return self._asegurar_columnas(tabla)

    def agregar(self, tabla: str, filas: list[dict]) -> None:
        cols = self._columnas(tabla)
        self.hojas[tabla].append_rows([[_celda(f.get(c, "")) for c in cols] for f in filas],
                                      value_input_option="RAW")

    def _fila(self, tabla, id_):
        ids = self.hojas[tabla].col_values(self._columnas(tabla).index("id") + 1)
        return ids.index(id_) + 1 if id_ in ids else None

    def actualizar(self, tabla: str, id_: str, cambios: dict) -> None:
        fila = self._fila(tabla, id_)
        if not fila:
            raise KeyError(f"{tabla}: no existe {id_}")
        cols = self._columnas(tabla)
        actual = self.hojas[tabla].row_values(fila) + [""] * len(cols)
        nueva = [_celda(cambios[c]) if c in cambios else actual[i] for i, c in enumerate(cols)]
        self.hojas[tabla].update(range_name=f"A{fila}", values=[nueva], value_input_option="RAW")

    def eliminar(self, tabla: str, ids: list[str]) -> None:
        for id_ in ids:   # de abajo hacia arriba no hace falta: se busca la fila cada vez
            fila = self._fila(tabla, id_)
            if fila:
                self.hojas[tabla].delete_rows(fila)


def _celda(v):
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


# ---------------------------------------------------------------- conexión con caché
@st.cache_resource(show_spinner="Conectando con el Google Sheet...")
def _sheet(sheet_id: str) -> Sheet:
    return Sheet(sheet_id, dict(st.secrets["gcp_service_account"]))


@st.cache_resource
def _memoria() -> Memoria:
    from core.demo import cargar_demo
    m = Memoria()
    cargar_demo(m)
    return m


def base():
    """Sheet si hay [sheet] id en secrets; si no, modo demo en memoria (solo con PRESUPUESTO_DEMO=1)."""
    try:
        sid = st.secrets.get("sheet", {}).get("id")
    except Exception:
        sid = None
    if sid:
        return _sheet(sid)
    if os.getenv("PRESUPUESTO_DEMO") == "1":
        return _memoria()
    st.error("Falta configurar el Google Sheet: agrega [sheet] id y [gcp_service_account] en .streamlit/secrets.toml.")
    st.stop()


def modo_demo() -> bool:
    return isinstance(base(), Memoria)


# Lecturas con caché corta: Streamlit reejecuta todo en cada clic y la API de Sheets tiene cuota por minuto.
# El esquema va en la llave de la caché: si una versión nueva del código agrega columnas, no se reutilizan
# lecturas guardadas por la versión anterior.
ESQUEMA = "|".join(f"{t}:{','.join(c)}" for t, c in TABLAS.items())


@st.cache_data(ttl=60, show_spinner=False)
def _leer_cache(tabla: str, version: int, esquema: str) -> pd.DataFrame:
    return base().leer(tabla)


def leer(tabla: str) -> pd.DataFrame:
    # _tipar otra vez: garantiza todas las columnas aunque la lectura venga de una caché anterior.
    return _tipar(tabla, _leer_cache(tabla, st.session_state.get("_version_datos", 0), ESQUEMA).copy())


def tocar() -> None:
    """Llamar después de escribir: invalida la caché de lecturas."""
    st.session_state["_version_datos"] = st.session_state.get("_version_datos", 0) + 1
    _leer_cache.clear()
