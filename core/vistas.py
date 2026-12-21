"""Piezas de interfaz que dependen de los datos del hogar (selector de mes, nombres)."""
from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from core.ui import MESES_CORTOS

MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre",
         "Noviembre", "Diciembre"]


def nombre_mes(mes: str) -> str:
    a, m = mes.split("-")
    return f"{MESES[int(m) - 1]} {a}"


def selector_mes(gastos: pd.DataFrame, key: str, col=None) -> str:
    """Meses con gastos + el mes actual; por defecto el más reciente."""
    hoy = date.today().strftime("%Y-%m")
    meses = sorted(set(gastos["fecha"].dt.strftime("%Y-%m")) | {hoy}, reverse=True) if not gastos.empty else [hoy]
    destino = col or st
    return destino.selectbox("Mes", meses, format_func=nombre_mes, key=key)


def mes_corto(mes: str) -> str:
    a, m = mes.split("-")
    return f"{MESES_CORTOS[int(m) - 1]} {a[2:]}"
