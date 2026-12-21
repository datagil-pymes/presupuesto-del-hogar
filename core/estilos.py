"""
Sistema de diseño de Presupuesto del hogar (mismo de Cuentas Claras), construido sobre la identidad visual
de Datágil (ver claude/identidad-visual-datagil.md del proyecto Datágil).

Paleta de marca:
    Azul Datágil (principal):              #0E2A6E
    Magenta (acento — nunca fondo grande
    ni texto de cuerpo):                    #EC4899
    Azul claro (fondos secundarios):        #E7ECFA
    Gris neutro (texto secundario, marca):  #64748B

Tipografía: Plus Jakarta Sans (Google Fonts) — ExtraBold 800 para títulos,
Medium/SemiBold 500-600 para texto de apoyo.

Nota de contraste: #64748B sobre blanco da ~4.5:1, justo en el límite de
legibilidad para texto chico (WCAG AA pide 4.5:1 para texto normal). Para
texto pequeño real (captions, ayudas) se usa un gris más oscuro
(#475569, ~7:1) y el gris de marca se reserva para íconos, bordes y texto
más grande, donde sí es seguro.

── Modo oscuro (ronda 2026-12-09) ──────────────────────────────────────────
Streamlit tiene DOS fuentes independientes de modo oscuro, y había que cubrir
las dos por separado:

1. El sistema operativo / navegador del visitante en modo oscuro, con la app
   en "System" (el valor por defecto). Esto se resuelve con `base = "light"`
   en .streamlit/config.toml: le dice a Streamlit que arranque siempre desde
   el tema claro en vez de heredar el del sistema, así los componentes
   nativos (inputs, tablas, alertas) no quedan oscuros mientras nuestro CSS
   sigue siendo claro.

2. El interruptor propio de Streamlit (menú ⋮ → System/Light/Dark, arriba a
   la derecha). Este interruptor vive en el navegador de cada persona, no en
   config.toml, y Streamlit SIEMPRE se lo deja disponible al usuario final —
   no hay forma soportada de ocultarlo. Cuando alguien elige "Dark" ahí,
   Streamlit recalcula sus propios componentes nativos con una paleta oscura
   (ya accesible, sin que tengamos que hacer nada), pero nuestro CSS
   (tarjetas, chips, textos con color de marca) se queda con los valores de
   modo claro "a la fuerza" si no hacemos algo — de ahí el reporte de
   "sigue teniendo el fondo blanco y se ve horrible".

   Streamlit no expone ese estado como un atributo estable en el HTML (se
   confirmó inspeccionando el DOM real: solo cambia una clase
   auto-generada tipo `st-emotion-cache-XXXXX` que es distinta en cada build
   de Streamlit, no algo a lo que podamos engancharnos con seguridad). Lo
   único que sí cambia de forma confiable es la propiedad CSS nativa
   `color-scheme` del contenedor de la app ("light" / "dark"). Por eso este
   módulo inyecta un fragmento de JavaScript muy pequeño (`_JS_TEMA`, vía
   `st.components.v1.html`) que lee ese valor cada ~400ms y lo copia a un
   atributo propio y estable `data-dg-theme="light|dark"` en el <html> de la
   página. Todo nuestro CSS reacciona a ese atributo, no al interruptor de
   Streamlit directamente.

   Riesgo a tener presente: esto se apoya en un detalle interno de
   Streamlit (`color-scheme` computado), no en una API oficial de temas. Es
   estable hoy (verificado contra Streamlit 1.68), pero si en el futuro se
   actualiza la versión de Streamlit y el modo oscuro "deja de pegar" en nuestros
   componentes (tarjetas, chips, textos de marca) sin que hayamos tocado
   este archivo, lo primero a revisar es este mecanismo.

Este módulo solo inyecta CSS (tokens + componentes) y expone las constantes
de color para que las vistas las reutilicen. Los componentes de marcado
(chips, avatares, tarjetas) viven en core/ui.py.
"""
from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components

# ── Paleta de marca (modo claro) ────────────────────────────────────────────
AZUL = "#0E2A6E"
MAGENTA = "#EC4899"
AZUL_CLARO = "#E7ECFA"
GRIS = "#64748B"

# Variante oscura del magenta, SOLO para texto/íconos blancos encima de un
# fondo magenta (botones en hover, ícono de transferencia). El magenta de
# marca (#EC4899) es demasiado claro para sostener 4.5:1 con texto blanco
# (da ~3.5:1, falla WCAG AA) — se verificó con un script de contraste sobre
# capturas reales; esta variante da ~6:1. No cambia en modo oscuro: el
# contraste de un ícono relleno con texto blanco no depende del fondo de la
# página, solo del propio color de relleno.
MAGENTA_TEXTO = "#BE185D"

# ── Tokens derivados — modo claro (no son de marca; resuelven estados) ─────
TEXTO = AZUL                  # color de títulos y texto "de marca"
TEXTO_SECUNDARIO = "#475569"  # gris más oscuro, seguro para texto chico
ACENTO_TEXTO = AZUL           # texto/ícono de acento sobre fondo de página o tarjeta
FONDO_APP = "#F8FAFC"
SUPERFICIE = "#FFFFFF"
BORDE = "#E2E8F0"

EXITO_BG, EXITO_FG = "#DCFCE7", "#15803D"
PELIGRO_BG, PELIGRO_FG = "#FEE2E2", "#B91C1C"
NEUTRO_BG, NEUTRO_FG = "#F1F5F9", "#475569"
MARCA_BG, MARCA_FG = AZUL_CLARO, AZUL

SHADOW_SM = "0 1px 2px rgba(14,42,110,0.07)"
SHADOW_MD = "0 6px 20px rgba(14,42,110,0.10)"

# ── Tokens — modo oscuro ────────────────────────────────────────────────────
# Fondo de app calcado del rgb(23,22,20) que Streamlit usa de verdad en su
# propio tema oscuro (verificado inspeccionando el DOM), para que nuestras
# tarjetas y los componentes nativos de Streamlit (inputs, tablas, alertas)
# se vean como una sola superficie y no como dos paletas pegadas.
AZUL_DARK = "#3D5AC4"          # relleno de marca, aclarado para que "pegue" sobre fondo oscuro
AZUL_CLARO_DARK = "#1C2439"    # panel/track oscuro (antes "azul clarito")
TEXTO_DARK = "#F1EFEC"
TEXTO_SECUNDARIO_DARK = "#A8A39A"
ACENTO_TEXTO_DARK = "#93B4FF"  # texto/ícono de acento legible sobre fondo oscuro
FONDO_APP_DARK = "#171614"
SUPERFICIE_DARK = "#201E1B"
BORDE_DARK = "#3D3A32"

EXITO_BG_DARK, EXITO_FG_DARK = "#12331F", "#4ADE80"
PELIGRO_BG_DARK, PELIGRO_FG_DARK = "#3A1414", "#FCA5A5"
NEUTRO_BG_DARK, NEUTRO_FG_DARK = "#2A2A28", "#D8D4CC"

SHADOW_SM_DARK = "0 1px 2px rgba(0,0,0,0.55)"
SHADOW_MD_DARK = "0 10px 26px rgba(0,0,0,0.55)"

# Pequeño script que copia el tema real de Streamlit (interruptor ⋮ → Dark)
# a un atributo propio y estable en <html>. Ver nota larga arriba.
_JS_TEMA = """
<script>
(function () {
    function sincronizarTema() {
        try {
            var doc = window.parent.document;
            var appEl = doc.querySelector('[data-testid="stApp"]');
            if (!appEl) { return; }
            var esquema = getComputedStyle(appEl).colorScheme || 'light';
            var tema = esquema.indexOf('dark') !== -1 ? 'dark' : 'light';
            if (doc.documentElement.getAttribute('data-dg-theme') !== tema) {
                doc.documentElement.setAttribute('data-dg-theme', tema);
            }
        } catch (e) {
            /* Sin acceso al documento padre (entorno embebido poco común):
               no hacemos nada y se queda en el tema claro por defecto. */
        }
    }
    sincronizarTema();
    setInterval(sincronizarTema, 400);
})();
</script>
"""

_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap');

:root {{
    --dg-azul: {AZUL};
    --dg-magenta: {MAGENTA};
    --dg-magenta-texto: {MAGENTA_TEXTO};
    --dg-azul-claro: {AZUL_CLARO};
    --dg-gris: {GRIS};
    --dg-texto: {TEXTO};
    --dg-texto-sec: {TEXTO_SECUNDARIO};
    --dg-acento-texto: {ACENTO_TEXTO};
    --dg-fondo: {FONDO_APP};
    --dg-superficie: {SUPERFICIE};
    --dg-borde: {BORDE};
    --dg-exito-bg: {EXITO_BG}; --dg-exito-fg: {EXITO_FG};
    --dg-peligro-bg: {PELIGRO_BG}; --dg-peligro-fg: {PELIGRO_FG};
    --dg-neutro-bg: {NEUTRO_BG}; --dg-neutro-fg: {NEUTRO_FG};
    --dg-radius-sm: 10px;
    --dg-radius-md: 16px;
    --dg-radius-lg: 22px;
    --dg-shadow-sm: {SHADOW_SM};
    --dg-shadow-md: {SHADOW_MD};
}}

/* ── Modo oscuro: mismo nombre de variable, valor distinto. Todo el CSS de
   abajo usa var(--dg-...), así que el resto del archivo no necesita
   duplicarse — ver _JS_TEMA arriba para cómo se decide este atributo. ── */
html[data-dg-theme="dark"] {{
    --dg-azul: {AZUL_DARK};
    --dg-azul-claro: {AZUL_CLARO_DARK};
    --dg-texto: {TEXTO_DARK};
    --dg-texto-sec: {TEXTO_SECUNDARIO_DARK};
    --dg-acento-texto: {ACENTO_TEXTO_DARK};
    --dg-fondo: {FONDO_APP_DARK};
    --dg-superficie: {SUPERFICIE_DARK};
    --dg-borde: {BORDE_DARK};
    --dg-exito-bg: {EXITO_BG_DARK}; --dg-exito-fg: {EXITO_FG_DARK};
    --dg-peligro-bg: {PELIGRO_BG_DARK}; --dg-peligro-fg: {PELIGRO_FG_DARK};
    --dg-neutro-bg: {NEUTRO_BG_DARK}; --dg-neutro-fg: {NEUTRO_FG_DARK};
    --dg-shadow-sm: {SHADOW_SM_DARK};
    --dg-shadow-md: {SHADOW_MD_DARK};
}}

/* ── Base ────────────────────────────────────────────────────────────── */
html, body, [class*="css"], [data-testid="stAppViewContainer"] {{
    font-family: 'Plus Jakarta Sans', sans-serif !important;
}}

[data-testid="stAppViewContainer"], [data-testid="stMain"] {{
    background: var(--dg-fondo) !important;
}}

/* Ancho completo: el contenido usa toda la pantalla con márgenes que crecen
   con el ancho (1rem en celular, hasta 3rem en monitores grandes). */
[data-testid="stMainBlockContainer"] {{
    max-width: 100% !important;
    padding: 1.25rem clamp(1rem, 2.5vw, 3rem) 3rem !important;
}}

h1, h2, h3, h4,
[data-testid="stHeading"] *,
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stMarkdownContainer"] h4 {{
    color: var(--dg-texto) !important;
    font-weight: 800 !important;
    letter-spacing: -0.01em;
}}

[data-testid="stCaptionContainer"], .stCaption, [data-testid="stCaptionContainer"] p {{
    color: var(--dg-texto-sec) !important;
}}

/* ── Sidebar ─────────────────────────────────────────────────────────── */
[data-testid="stSidebar"] {{
    background-color: var(--dg-azul-claro) !important;
}}
[data-testid="stSidebarHeader"] img, [data-testid="stLogo"] {{
    height: 2.6rem !important;
    max-width: 100% !important;
}}
[data-testid="stSidebar"] * {{
    color: var(--dg-acento-texto) !important;
}}
[data-testid="stSidebar"] .dg-avatar, [data-testid="stSidebar"] .dg-avatar * {{
    color: #FFFFFF !important;
}}

/* Navegación de páginas (st.navigation) */
[data-testid="stSidebarNav"] a {{
    border-radius: var(--dg-radius-sm) !important;
    font-weight: 600 !important;
}}
[data-testid="stSidebarNav"] a[aria-current="page"] {{
    background: var(--dg-azul) !important;
}}
[data-testid="stSidebarNav"] a[aria-current="page"] * {{
    color: #FFFFFF !important;
}}
[data-testid="stSidebarNavSeparator"] {{ display: none; }}
[data-testid="stNavSectionHeader"] * {{
    text-transform: uppercase; letter-spacing: .06em; font-size: 11px !important; font-weight: 800 !important;
    color: var(--dg-texto-sec) !important;
}}
.dg-marca {{ display:flex; align-items:center; gap:10px; margin: 2px 0 10px 0; }}
.dg-marca-logo {{ width:34px; height:34px; border-radius:10px; background: var(--dg-azul);
    color:#FFFFFF !important; display:flex; align-items:center; justify-content:center; font-weight:800; }}
.dg-marca-nombre {{ font-weight:800; font-size:16px; line-height:1.1; }}
.dg-marca-sub {{ font-size:11.5px; color: var(--dg-texto-sec) !important; }}

/* ── Encabezado de página ─────────────────────────────────────────────── */
.dg-titulo {{ font-size: 30px !important; font-weight: 800 !important; color: var(--dg-texto) !important; letter-spacing: -0.02em; margin: 0 !important; line-height: 1.2 !important; }}
.dg-subtitulo {{ color: var(--dg-texto-sec) !important; font-size: 14.5px !important; margin: 4px 0 16px 0 !important; }}
.dg-acento {{ height: 5px; width: 64px; border-radius: 999px;
    background: linear-gradient(90deg, var(--dg-azul), var(--dg-magenta)); margin: 6px 0 4px 0; }}

/* ── Tarjeta de aviso (alertas de la página de inicio) ───────────────── */
.dg-aviso {{ display:flex; gap:12px; align-items:flex-start; background: var(--dg-superficie);
    border:1px solid var(--dg-borde); border-left: 5px solid var(--dg-gris); border-radius: var(--dg-radius-md);
    padding: 12px 16px; margin-bottom: 10px; box-shadow: var(--dg-shadow-sm); }}
.dg-aviso-peligro {{ border-left-color: var(--dg-peligro-fg); }}
.dg-aviso-alerta {{ border-left-color: #B45309; }}
.dg-aviso-ok {{ border-left-color: var(--dg-exito-fg); }}
.dg-aviso-marca {{ border-left-color: var(--dg-azul); }}
.dg-aviso-titulo {{ font-weight: 800; color: var(--dg-texto); font-size: 14.5px; }}
.dg-aviso-texto {{ color: var(--dg-texto-sec); font-size: 13.5px; margin-top: 2px; }}
.dg-aviso-monto {{ margin-left:auto; font-weight:800; color: var(--dg-texto); white-space:nowrap; }}

/* ── Barras de presupuesto ───────────────────────────────────────────── */
.dg-barra {{ background: var(--dg-superficie); border:1px solid var(--dg-borde); border-radius: var(--dg-radius-md);
    padding: 12px 16px; margin-bottom: 10px; box-shadow: var(--dg-shadow-sm); }}
.dg-barra-cab {{ display:flex; align-items:center; gap:10px; flex-wrap:wrap; margin-bottom:8px; }}
.dg-barra-nombre {{ font-weight:800; color: var(--dg-texto); flex: 1 1 140px; }}
.dg-barra-cifras {{ color: var(--dg-texto-sec); font-size: 13.5px; font-weight:600; }}
.dg-barra-fondo {{ height: 10px; border-radius: 999px; background: var(--dg-azul-claro); overflow:hidden; }}
.dg-barra-relleno {{ height: 100%; border-radius: 999px; transition: width .3s ease; }}
.dg-chip-alerta {{ background: #FEF3C7; color: #92400E; }}

/* ── Tabs como control segmentado (píldora) ─────────────────────────── */
[data-testid="stTabs"] [role="tablist"] {{
    background: var(--dg-azul-claro);
    border-radius: 999px;
    padding: 4px;
    gap: 2px;
    border: none !important;
}}
[data-testid="stTabs"] [data-baseweb="tab-highlight"] {{
    display: none !important;
}}
[data-testid="stTab"] {{
    border-radius: 999px !important;
    padding: 8px 18px !important;
    font-weight: 700 !important;
    color: var(--dg-texto-sec) !important;
    transition: background 0.15s ease, color 0.15s ease;
}}
[data-testid="stTab"]:hover {{
    color: var(--dg-texto) !important;
}}
[data-testid="stTab"][aria-selected="true"], [data-testid="stTab"][data-selected="true"] {{
    background: var(--dg-azul) !important;
    color: #FFFFFF !important;
}}
[data-testid="stTab"] p {{
    color: inherit !important;
    font-weight: inherit !important;
}}

/* ── Botones: jerarquía clara primario / secundario / peligro ─────────
   Nota: st.form_submit_button NO usa kind="primary"/"secondary" como
   st.button — usa "primaryFormSubmit"/"secondaryFormSubmit". Si solo se
   cubre el primer par, todos los botones dentro de un st.form (login,
   crear plan, agregar participante, registrar gasto...) quedan sin
   nuestro estilo y caen al tema por defecto de Streamlit — por eso cada
   regla de esta sección cubre ambas variantes explícitamente. */
button[kind="primary"], button[kind="primaryFormSubmit"] {{
    background-color: var(--dg-azul) !important;
    border: 1px solid var(--dg-azul) !important;
    color: #FFFFFF !important;
    font-weight: 700 !important;
    border-radius: var(--dg-radius-sm) !important;
    box-shadow: var(--dg-shadow-sm);
    transition: transform 0.12s ease, box-shadow 0.12s ease, background 0.12s ease;
}}
button[kind="primary"]:hover, button[kind="primaryFormSubmit"]:hover {{
    background-color: var(--dg-magenta-texto) !important;
    border-color: var(--dg-magenta-texto) !important;
    transform: translateY(-1px);
    box-shadow: var(--dg-shadow-md);
}}
button[kind="secondary"], button[kind="secondaryFormSubmit"] {{
    background-color: transparent !important;
    border: 1.5px solid var(--dg-azul) !important;
    color: var(--dg-acento-texto) !important;
    font-weight: 700 !important;
    border-radius: var(--dg-radius-sm) !important;
}}
button[kind="secondary"]:hover, button[kind="secondaryFormSubmit"]:hover {{
    background-color: var(--dg-azul-claro) !important;
}}
button[kind="primary"] p, button[kind="secondary"] p,
button[kind="primaryFormSubmit"] p, button[kind="secondaryFormSubmit"] p {{
    color: inherit !important;
}}

/* Botones marcados como peligrosos (ver core/ui.py: envueltos en
   st.container(key=f"danger_...")) — selector por substring para no
   depender de la clave exacta de cada instancia. */
div[class*="st-key-danger_"] button[kind="secondary"],
div[class*="st-key-danger_"] button[kind="secondaryFormSubmit"] {{
    border-color: var(--dg-peligro-fg) !important;
    color: var(--dg-peligro-fg) !important;
}}
div[class*="st-key-danger_"] button[kind="secondary"]:hover,
div[class*="st-key-danger_"] button[kind="secondaryFormSubmit"]:hover {{
    background-color: var(--dg-peligro-bg) !important;
}}
div[class*="st-key-danger_"] button[kind="primary"],
div[class*="st-key-danger_"] button[kind="primaryFormSubmit"] {{
    background-color: var(--dg-peligro-fg) !important;
    border-color: var(--dg-peligro-fg) !important;
}}

/* ── Tarjetas: cualquier contenedor con key="card_..." ──────────────── */
div[class*="st-key-card_"] {{
    background: var(--dg-superficie);
    border: 1px solid var(--dg-borde) !important;
    border-radius: var(--dg-radius-md) !important;
    box-shadow: var(--dg-shadow-sm);
    padding: 4px 4px;
    margin-bottom: 14px;
    transition: box-shadow 0.15s ease;
}}
div[class*="st-key-card_"]:hover {{
    box-shadow: var(--dg-shadow-md);
}}

/* ── Formularios y expanders con el mismo lenguaje de tarjeta ───────── */
[data-testid="stForm"] {{
    background: var(--dg-superficie);
    border: 1px solid var(--dg-borde) !important;
    border-radius: var(--dg-radius-md) !important;
    box-shadow: var(--dg-shadow-sm);
}}
[data-testid="stExpander"] {{
    border: 1px solid var(--dg-borde) !important;
    border-radius: var(--dg-radius-md) !important;
    box-shadow: var(--dg-shadow-sm);
    overflow: hidden;
}}

/* ── Métricas como tarjeta-estadística ───────────────────────────────── */
[data-testid="stMetric"] {{
    background: var(--dg-superficie);
    border: 1px solid var(--dg-borde);
    border-radius: var(--dg-radius-md);
    padding: 16px 20px;
    box-shadow: var(--dg-shadow-sm);
}}
[data-testid="stMetricValue"] {{
    color: var(--dg-texto) !important;
    font-weight: 800 !important;
}}
[data-testid="stMetricValue"] > div {{
    font-size: 1.65rem !important;
    letter-spacing: -0.02em;
}}
[data-testid="stMetricLabel"] {{
    color: var(--dg-texto-sec) !important;
}}

/* ── Alertas: radios consistentes con el resto ──────────────────────── */
[data-testid="stAlertContainer"] {{
    border-radius: var(--dg-radius-sm) !important;
}}

/* ── Chips de estado/saldo (ver core/ui.py) ─────────────────────────── */
.dg-chip {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 3px 12px;
    border-radius: 999px;
    font-size: 12.5px;
    font-weight: 700;
    line-height: 1.6;
    white-space: nowrap;
}}
.dg-chip-exito {{ background: var(--dg-exito-bg); color: var(--dg-exito-fg); }}
.dg-chip-peligro {{ background: var(--dg-peligro-bg); color: var(--dg-peligro-fg); }}
.dg-chip-neutro {{ background: var(--dg-neutro-bg); color: var(--dg-neutro-fg); }}
.dg-chip-marca {{ background: var(--dg-azul-claro); color: var(--dg-acento-texto); }}

/* ── Fila "persona": avatar + nombre + chips, responsive sin columnas ── */
.dg-fila-persona {{
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    padding: 10px 6px;
}}
.dg-avatar {{
    width: 34px;
    height: 34px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 800;
    font-size: 13px;
    flex-shrink: 0;
}}
.dg-fila-nombre {{
    font-weight: 700;
    color: var(--dg-texto);
    flex: 1 1 110px;
    min-width: 0;
    overflow-wrap: anywhere;
}}
.dg-fila-chips {{
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
}}

/* ── Transferencias ("quién le debe a quién") ────────────────────────── */
.dg-transfer {{
    display: flex;
    align-items: center;
    gap: 12px;
    background: var(--dg-azul-claro);
    border-radius: var(--dg-radius-md);
    padding: 12px 16px;
    margin-bottom: 10px;
    flex-wrap: wrap;
}}
.dg-transfer-icon {{
    width: 34px;
    height: 34px;
    border-radius: 50%;
    background: var(--dg-magenta-texto);
    color: #FFFFFF;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 15px;
    flex-shrink: 0;
}}
.dg-transfer-texto {{
    flex: 1 1 160px;
    color: var(--dg-texto);
    font-size: 14px;
}}
.dg-transfer-monto {{
    font-weight: 800;
    color: var(--dg-texto);
    font-size: 15.5px;
    white-space: nowrap;
}}

/* ── Gastos: tarjeta con barra de acento ─────────────────────────────── */
.dg-gasto-barra {{
    display: flex;
    gap: 12px;
    align-items: flex-start;
}}
.dg-gasto-acento {{
    width: 4px;
    border-radius: 4px;
    background: var(--dg-magenta);
    align-self: stretch;
    flex-shrink: 0;
}}
.dg-gasto-concepto {{
    font-weight: 700;
    color: var(--dg-texto);
    font-size: 15px;
}}
.dg-gasto-valor {{
    font-weight: 800;
    color: var(--dg-texto);
}}

/* ── Categorías (Miembros y categorías): nombre + chips en una tarjeta ── */
.dg-cat {{ padding: 6px 8px 12px 8px; display: flex; flex-direction: column; gap: 6px; }}
.dg-cat-nombre {{ font-weight: 800; font-size: 16px; color: var(--dg-texto); overflow-wrap: anywhere; }}
div[class*="st-key-card_cat_"] {{ margin-bottom: 10px; padding: 6px 10px !important; }}
/* El botón de desactivar va envuelto en un contenedor (para pintarlo de rojo); su envoltorio
   no debe estirarse dentro de la fila horizontal de botones. */
[data-testid="stLayoutWrapper"]:has(> div[class*="st-key-danger_desact_"]),
div[class*="st-key-danger_desact_"] {{ width: auto !important; flex: 0 0 auto !important; }}

/* ── Movimientos: encabezado de día y tarjeta de gasto ──────────────── */
.dg-dia {{ display:flex; justify-content:space-between; align-items:baseline; margin: 18px 4px 8px 4px;
    font-weight: 800; font-size: 13px; letter-spacing: .04em; text-transform: uppercase; color: var(--dg-texto-sec); }}
.dg-mov {{ display:flex; gap: 12px; align-items: stretch; padding: 6px 4px 10px 4px; }}
.dg-mov-punto {{ width: 5px; border-radius: 4px; flex-shrink: 0; }}
.dg-mov-cuerpo {{ flex: 1; min-width: 0; display:flex; flex-direction:column; gap: 6px; }}
.dg-mov-cab {{ display:flex; justify-content:space-between; gap: 12px; align-items: baseline; }}
.dg-mov-concepto {{ font-weight: 800; font-size: 15.5px; color: var(--dg-texto); overflow-wrap: anywhere; }}
.dg-mov-valor {{ font-weight: 800; font-size: 16px; color: var(--dg-texto); white-space: nowrap; }}
div[class*="st-key-card_mov_"] {{ margin-bottom: 8px; padding: 4px 10px !important; }}
[data-testid="stLayoutWrapper"]:has(> div[class*="st-key-danger_del_"]),
div[class*="st-key-danger_del_"] {{ width: auto !important; flex: 0 0 auto !important; }}

/* ── Resumen: tarjeta por persona (pagó vs le correspondía) ─────────── */
.dg-pers {{ padding: 6px 8px 10px 8px; display:flex; flex-direction:column; gap: 8px; }}
.dg-pers-grid {{ display:grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
.dg-pers-grid > div {{ display:flex; flex-direction:column; }}
.dg-pers-grid span {{ font-size: 12.5px; color: var(--dg-texto-sec); }}
.dg-pers-grid b {{ font-size: 1.35rem; font-weight: 800; color: var(--dg-texto); letter-spacing: -0.02em; }}
.dg-pers-grid small {{ font-size: 12px; color: var(--dg-texto-sec); font-weight: 600; }}
.dg-pers-barra {{ height: 8px; border-radius: 999px; background: var(--dg-azul-claro); overflow: hidden; }}
.dg-pers-barra > div {{ height: 100%; border-radius: 999px; }}
.dg-pers-barra-toca > div {{ background: var(--dg-gris); }}
.dg-pers-nota {{ font-size: 11.5px; color: var(--dg-texto-sec); }}
.dg-pers-saldo {{ font-size: 13px; color: var(--dg-texto-sec); font-weight: 600; }}

/* ── Login: tarjeta centrada con acento de marca ──────────────────────── */
.dg-login-acento {{
    height: 6px;
    border-radius: 999px;
    background: linear-gradient(90deg, var(--dg-azul), var(--dg-magenta));
    margin-bottom: 18px;
}}

/* Login: tarjeta centrada de ancho fijo (no depende de columnas) */
div[class*="st-key-card_login"] {{
    max-width: 460px;
    margin: 9vh auto 0 auto;
}}

/* Avisos: el monto baja de línea si no cabe */
.dg-aviso {{ flex-wrap: wrap; }}
.dg-aviso > div:first-child {{ flex: 1 1 180px; min-width: 0; }}

/* ── Responsive ──────────────────────────────────────────────────────────
   Streamlit solo apila columnas por debajo de 640 px. Entre 640 y 1100 px
   (tablets, portátiles pequeños) se apretaban las 4 métricas y los paneles
   lado a lado. Dos marcadores, puestos con ui.kpis() y ui.lados():
     · st-key-kpis_*  → métricas: 4 por fila, 2 en tablet, 1 en celular.
     · st-key-lado_*  → paneles izquierda/derecha: se apilan en tablet.
   Se usa :has() (Chrome, Edge, Safari y Firefox actuales). */
@media (max-width: 1100px) {{
    div[class*="st-key-kpis_"] [data-testid="stHorizontalBlock"] {{
        flex-wrap: wrap !important;
        row-gap: 1rem;
    }}
    div[class*="st-key-kpis_"] [data-testid="stColumn"] {{
        flex: 1 1 calc(50% - 1rem) !important;
        min-width: calc(50% - 1rem) !important;
    }}
}}
@media (max-width: 1024px) {{
    [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] div[class*="st-key-lado_"]) {{
        flex-wrap: wrap !important;
        row-gap: 1.25rem !important;
    }}
    [data-testid="stColumn"]:has(div[class*="st-key-lado_"]) {{
        flex: 1 1 100% !important;
        min-width: 100% !important;
        width: 100% !important;
    }}
}}
@media (max-width: 640px) {{
    /* Celular: métricas de a 2, más compactas (en vez de 4 tarjetas apiladas) */
    div[class*="st-key-kpis_"] [data-testid="stHorizontalBlock"] {{
        flex-direction: row !important;
        gap: .6rem !important;
        row-gap: .6rem !important;
    }}
    div[class*="st-key-kpis_"] [data-testid="stColumn"] {{
        flex: 1 1 calc(50% - .6rem) !important;
        min-width: calc(50% - .6rem) !important;
        width: calc(50% - .6rem) !important;
    }}
    div[class*="st-key-kpis_"] [data-testid="stMetric"] {{ padding: 10px 12px; }}
    div[class*="st-key-kpis_"] [data-testid="stMetricLabel"] p {{ font-size: 12px !important; }}
    div[class*="st-key-kpis_"] [data-testid="stMetricValue"] > div {{ font-size: 1.15rem !important; }}
    /* Tarjetas por persona del Resumen: una por fila en celular (tienen mucho contenido) */
    div[class*="st-key-kpis_personas"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{
        flex: 1 1 100% !important;
        min-width: 100% !important;
        width: 100% !important;
    }}
    .dg-titulo {{ font-size: 24px !important; }}
    .dg-subtitulo {{ font-size: 13.5px !important; margin-bottom: 10px !important; }}
    [data-testid="stMetric"] {{ padding: 12px 16px; }}
    [data-testid="stMetricValue"] > div {{ font-size: 1.4rem !important; }}
    /* Pestañas: se desplazan de lado en vez de partirse en dos líneas */
    [data-testid="stTabs"] [role="tablist"] {{ overflow-x: auto; flex-wrap: nowrap; scrollbar-width: none; }}
    [data-testid="stTab"] {{ padding: 6px 12px !important; white-space: nowrap; }}
    .dg-fila-nombre {{ flex-basis: 100%; }}
    .dg-aviso, .dg-barra, .dg-transfer {{ padding: 10px 12px; }}
    div[class*="st-key-card_login"] {{ margin-top: 4vh; }}
}}
</style>
"""


def inyectar() -> None:
    """Llamar una sola vez, justo después de st.set_page_config()."""
    st.markdown(_CSS, unsafe_allow_html=True)
    components.html(_JS_TEMA, height=0, width=0)