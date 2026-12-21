"""Componentes de interfaz (mismo lenguaje visual de Cuentas Claras, sobre core/estilos.py).

Solo generan marcado o envoltorios de layout; la lógica vive en core/*.py.
"""
from __future__ import annotations

from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.estilos import AZUL, GRIS, MAGENTA

AZUL_MEDIO = "#93A8E3"
SERIES = [AZUL, MAGENTA, AZUL_MEDIO, "#0F766E", "#B45309", "#7C3AED", GRIS]


def pesos(v) -> str:
    v = 0 if v is None or pd.isna(v) else v
    return ("-" if v < 0 else "") + f"${abs(v):,.0f}".replace(",", ".")


def millones(v) -> str:
    v = 0 if v is None or pd.isna(v) else v
    return ("-" if v < 0 else "") + f"${abs(v) / 1e6:,.2f} M".replace(",", "X").replace(".", ",").replace("X", ".")


def encabezado(titulo: str, subtitulo: str = "") -> None:
    st.markdown(f"<div class='dg-acento'></div><p class='dg-titulo'>{escape(titulo)}</p>"
                + (f"<p class='dg-subtitulo'>{escape(subtitulo)}</p>" if subtitulo else ""),
                unsafe_allow_html=True)


def marca(nombre: str, sub: str) -> None:
    st.markdown(f"<div class='dg-marca'><div class='dg-marca-logo'>D</div><div>"
                f"<div class='dg-marca-nombre'>{escape(nombre)}</div>"
                f"<div class='dg-marca-sub'>{escape(sub)}</div></div></div>", unsafe_allow_html=True)


def chip(texto: str, variante: str = "neutro") -> str:
    """variante: 'exito' | 'peligro' | 'neutro' | 'marca'"""
    return f'<span class="dg-chip dg-chip-{variante}">{escape(texto)}</span>'


def aviso(titulo: str, texto: str = "", nivel: str = "marca", monto: str = "") -> None:
    """Tarjeta de aviso con borde de color. nivel: 'peligro' | 'alerta' | 'ok' | 'marca'"""
    st.markdown(f"<div class='dg-aviso dg-aviso-{nivel}'><div>"
                f"<div class='dg-aviso-titulo'>{escape(titulo)}</div>"
                + (f"<div class='dg-aviso-texto'>{escape(texto)}</div>" if texto else "")
                + "</div>" + (f"<div class='dg-aviso-monto'>{escape(monto)}</div>" if monto else "") + "</div>",
                unsafe_allow_html=True)


def tarjeta(key: str):
    """Contenedor con look de tarjeta (fondo blanco, sombra suave, bordes redondeados)."""
    return st.container(key=f"card_{key}", border=True)


def kpis(key: str, n: int):
    """Fila de métricas responsive: n por fila en escritorio, 2 en tablet, 1 en celular."""
    with st.container(key=f"kpis_{key}"):
        return st.columns(n)


def lados(key: str, proporcion=(1, 1), gap: str = "large"):
    """Dos paneles lado a lado que se apilan en tablet y celular.

    Devuelve dos contenedores; úsalos con `with izq:` / `with der:`.
    """
    a, b = st.columns(list(proporcion), gap=gap)
    return a.container(key=f"lado_{key}_a"), b.container(key=f"lado_{key}_b")


def figura(fig: go.Figure, alto: int = 360) -> go.Figure:
    """Plotly con la tipografía y los colores de Datágil, números con formato colombiano."""
    fig.update_layout(
        height=alto, separators=",.", margin=dict(t=30, b=10, l=10, r=10),
        font=dict(family="Plus Jakarta Sans, sans-serif", color=AZUL, size=13),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", colorway=SERIES,
        legend=dict(orientation="h", y=1.12, x=0, title=None),
        hoverlabel=dict(font_family="Plus Jakarta Sans, sans-serif"))
    fig.update_xaxes(showgrid=False, linecolor="#E2E8F0")
    fig.update_yaxes(gridcolor="#E2E8F0", zerolinecolor="#CBD5E1")
    return fig


MESES_CORTOS = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]


def mes_corto(mes: str) -> str:
    """'2026-09' -> 'Sep 26'"""
    a, m = str(mes).split("-")[:2]
    return f"{MESES_CORTOS[int(m) - 1]} {a[2:]}"


def tasa(valor: float) -> str:
    return f"{valor:.1f}".replace(".", ",") + " % E.A."


# ---------------------------------------------------------------- personas y cuentas (como Cuentas Claras)
AVATAR_COLORES = ["#0E2A6E", "#BE185D", "#0F766E", "#92400E", "#B91C1C", "#7C3AED"]


def avatar(nombre: str, indice: int) -> str:
    color = AVATAR_COLORES[indice % len(AVATAR_COLORES)]
    return (f"<div class='dg-avatar' style='background:{color};color:#FFFFFF;'>"
            f"{escape((nombre or '?')[:1].upper())}</div>")


def fila_persona(nombre: str, indice: int, chips_html: str = "", detalle: str = "") -> None:
    extra = f"<br><span style='font-weight:500;font-size:12.5px;color:var(--dg-texto-sec)'>{escape(detalle)}</span>" if detalle else ""
    st.markdown(f"<div class='dg-fila-persona'>{avatar(nombre, indice)}"
                f"<span class='dg-fila-nombre'>{escape(nombre)}{extra}</span>"
                f"<span class='dg-fila-chips'>{chips_html}</span></div>", unsafe_allow_html=True)


def chip_saldo(saldo: float) -> str:
    from core.reparto import TOLERANCIA
    if saldo > TOLERANCIA:
        return chip(f"Le deben {pesos(saldo)}", "exito")
    if saldo < -TOLERANCIA:
        return chip(f"Debe {pesos(-saldo)}", "peligro")
    return chip("A paz y salvo", "neutro")


def transferencia(de: str, para: str, monto: float) -> None:
    st.markdown(f"<div class='dg-transfer'><div class='dg-transfer-icon'>⇄</div>"
                f"<div class='dg-transfer-texto'><strong>{escape(de)}</strong> le debe a "
                f"<strong>{escape(para)}</strong></div><div class='dg-transfer-monto'>{pesos(monto)}</div></div>",
                unsafe_allow_html=True)


ESTADO_CHIP = {"Bien": "exito", "Cuidado": "alerta", "Completo": "marca", "Pasado": "peligro"}


def barra(categoria: str, real: float, presupuesto: float, estado: str) -> None:
    """Barra de avance del presupuesto de una categoría, con su estado."""
    pct = min(real / presupuesto, 1.0) * 100 if presupuesto else 0
    color = {"Bien": "var(--dg-exito-fg)", "Cuidado": "#B45309", "Completo": "var(--dg-azul)",
             "Pasado": "var(--dg-peligro-fg)"}.get(estado, "var(--dg-gris)")
    st.markdown(
        f"<div class='dg-barra'><div class='dg-barra-cab'><span class='dg-barra-nombre'>{escape(categoria)}</span>"
        f"<span class='dg-barra-cifras'>{pesos(real)} de {pesos(presupuesto)}</span>"
        f"{chip(estado, ESTADO_CHIP.get(estado, 'neutro')) if estado else ''}</div>"
        f"<div class='dg-barra-fondo'><div class='dg-barra-relleno' style='width:{pct:.0f}%;background:{color}'></div>"
        f"</div></div>", unsafe_allow_html=True)
