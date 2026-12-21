"""Quién está usando la app y en qué hogar.

Producción: login de Google con `st.login` (secrets [auth]). La app solo recibe correo y nombre.
Modo local (PRESUPUESTO_LOCAL_CORREO="a@x.com,b@x.com", sin [auth]): Sheet real, sin Google; el usuario
se elige en la barra lateral. Solo para probar en tu PC: nunca se configura en Streamlit Cloud.
Modo demo (PRESUPUESTO_DEMO=1, sin [auth]): datos en memoria; se elige el usuario de prueba.
Acceso por invitación: entran los administradores de secrets [acceso] y los correos invitados a un hogar.
"""
from __future__ import annotations

import os

import streamlit as st

from core import datos


def _secreto(seccion: str) -> dict:
    try:
        return dict(st.secrets.get(seccion, {}))
    except Exception:   # sin secrets.toml
        return {}


def login_configurado() -> bool:
    return bool(_secreto("auth"))


def usuario() -> dict | None:
    """{'correo', 'nombre'} del usuario con sesión, o None si no ha entrado."""
    if login_configurado():
        if not st.user.is_logged_in:
            return None
        correo = str(st.user.get("email", "")).lower()
        return {"correo": correo, "nombre": st.user.get("given_name") or st.user.get("name") or correo}
    locales = [c.strip().lower() for c in os.getenv("PRESUPUESTO_LOCAL_CORREO", "").split(",") if c.strip()]
    if locales:
        correo = st.sidebar.selectbox("Probando como", locales, key="usuario_local") if len(locales) > 1 \
            else locales[0]
        st.sidebar.caption("Modo local: sin login de Google.")
        return {"correo": correo, "nombre": correo.split("@")[0].split(".")[0].title()}
    if os.getenv("PRESUPUESTO_DEMO") == "1":
        from core.demo import C, L
        correo = st.sidebar.selectbox("Usuario de prueba", [C, L], key="usuario_demo")
        return {"correo": correo, "nombre": "Christian" if correo == C else "Laura"}
    return None


def administradores() -> list[str]:
    return [c.lower() for c in _secreto("acceso").get("administradores", [])]


def puede_entrar(correo: str) -> bool:
    return correo in administradores() or datos.invitado_en_algun_hogar(correo)


def puede_crear_hogar(correo: str) -> bool:
    return correo in administradores() or os.getenv("PRESUPUESTO_DEMO") == "1"


def salir() -> None:
    for k in ("hogar", "_version_datos"):
        st.session_state.pop(k, None)
    if login_configurado():
        st.logout()
    else:
        st.rerun()


# ---------------------------------------------------------------- contexto de la página
def guardar_contexto(**valores) -> None:
    st.session_state["_ctx"] = valores


def ctx() -> dict:
    c = st.session_state.get("_ctx")
    if not c or not c.get("hogar"):
        st.info("Crea un hogar para empezar.")
        st.stop()
    return c
