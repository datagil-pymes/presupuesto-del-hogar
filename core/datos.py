"""Operaciones del hogar sobre el almacenamiento, siempre filtradas por el hogar activo.

Regla de seguridad: toda lectura pasa por `del_hogar()` y toda escritura valida que el usuario sea
miembro (o administrador para cambiar miembros y categorías). Un id que llega de la interfaz nunca
se usa sin comprobar que pertenece al hogar.
"""
from __future__ import annotations

import pandas as pd

from core import sheets
from core.reparto import REPARTOS, escribir_fijos

CATEGORIAS_INICIALES = [
    ("Arriendo", "porcentaje", 1_050_000),
    ("Mercado y aseo", "porcentaje", 1_200_000),
    ("Cuota apartamento (Fideicomiso)", "iguales", 2_000_000),
]


class SinPermiso(Exception):
    pass


def _b():
    return sheets.base()


def _escribio():
    sheets.tocar()


# ---------------------------------------------------------------- lecturas
def del_hogar(tabla: str, id_hogar: str) -> pd.DataFrame:
    df = sheets.leer(tabla)
    return df[df["id_hogar"] == id_hogar].reset_index(drop=True)


def hogares_de(correo: str) -> pd.DataFrame:
    m = sheets.leer("Miembros")
    ids = m.loc[m["correo"].str.lower() == correo.lower(), "id_hogar"].unique()
    h = sheets.leer("Hogares")
    return h[h["id"].isin(ids)].sort_values("creado_en").reset_index(drop=True)


def miembros(id_hogar: str) -> pd.DataFrame:
    return del_hogar("Miembros", id_hogar).sort_values("agregado_en").reset_index(drop=True)


def es_miembro(id_hogar: str, correo: str) -> bool:
    return correo.lower() in miembros(id_hogar)["correo"].str.lower().tolist()


def es_admin(id_hogar: str, correo: str) -> bool:
    m = miembros(id_hogar)
    return bool(((m["correo"].str.lower() == correo.lower()) & (m["rol"] == "admin")).any())


def invitado_en_algun_hogar(correo: str) -> bool:
    return correo.lower() in sheets.leer("Miembros")["correo"].str.lower().tolist()


def nombres(id_hogar: str) -> dict[str, str]:
    m = miembros(id_hogar)
    return {c: (n or c.split("@")[0]) for c, n in zip(m["correo"], m["nombre"])}


def gastos(id_hogar: str) -> pd.DataFrame:
    g = del_hogar("Gastos", id_hogar)
    g["fecha"] = pd.to_datetime(g["fecha"], errors="coerce")
    return g.dropna(subset=["fecha"]).sort_values("fecha", ascending=False).reset_index(drop=True)


def pagos(id_hogar: str) -> pd.DataFrame:
    p = del_hogar("Pagos", id_hogar)
    p["fecha"] = pd.to_datetime(p["fecha"], errors="coerce")
    return p


# ---------------------------------------------------------------- validaciones
def _exigir_miembro(id_hogar, correo):
    if not es_miembro(id_hogar, correo):
        raise SinPermiso("No eres miembro de este hogar.")


def _exigir_admin(id_hogar, correo):
    if not es_admin(id_hogar, correo):
        raise SinPermiso("Solo un administrador del hogar puede hacer esto.")


def _del_hogar_o_error(tabla, id_hogar, id_):
    df = del_hogar(tabla, id_hogar)
    if id_ not in df["id"].tolist():
        raise SinPermiso("Ese registro no es de este hogar.")
    return df[df["id"] == id_].iloc[0]


# ---------------------------------------------------------------- hogares y miembros
def crear_hogar(nombre: str, correo: str, nombre_usuario: str) -> str:
    id_hogar = sheets.nuevo_id()
    _b().agregar("Hogares", [{"id": id_hogar, "nombre": nombre.strip(), "creado_por": correo.lower(),
                              "creado_en": sheets.ahora()}])
    _b().agregar("Miembros", [{"id": sheets.nuevo_id(), "id_hogar": id_hogar, "correo": correo.lower(),
                               "nombre": nombre_usuario, "rol": "admin", "estado": "activo",
                               "agregado_en": sheets.ahora()}])
    _b().agregar("Categorias", [{"id": sheets.nuevo_id(), "id_hogar": id_hogar, "nombre": n, "reparto": rep,
                                 "presupuesto": v, "fijos": "", "activa": True, "orden": i + 1}
                                for i, (n, rep, v) in enumerate(CATEGORIAS_INICIALES)])
    _escribio()
    return id_hogar


def invitar(id_hogar: str, quien: str, correo: str, nombre: str, rol: str = "miembro") -> None:
    _exigir_admin(id_hogar, quien)
    correo = correo.strip().lower()
    if "@" not in correo:
        raise ValueError("Escribe un correo válido.")
    if es_miembro(id_hogar, correo):
        raise ValueError("Ese correo ya está en el hogar.")
    _b().agregar("Miembros", [{"id": sheets.nuevo_id(), "id_hogar": id_hogar, "correo": correo,
                               "nombre": nombre.strip(), "rol": rol, "estado": "invitado",
                               "agregado_en": sheets.ahora()}])
    _escribio()


def activar_si_invitado(correo: str, nombre_google: str) -> None:
    """La primera vez que un invitado entra, queda activo (y toma su nombre de Google si no tenía)."""
    m = sheets.leer("Miembros")
    pend = m[(m["correo"].str.lower() == correo.lower()) & (m["estado"] == "invitado")]
    for _, r in pend.iterrows():
        _b().actualizar("Miembros", r["id"], {"estado": "activo", "nombre": r["nombre"] or nombre_google})
    if not pend.empty:
        _escribio()


def quitar_miembro(id_hogar: str, quien: str, id_miembro: str) -> None:
    _exigir_admin(id_hogar, quien)
    fila = _del_hogar_o_error("Miembros", id_hogar, id_miembro)
    if fila["correo"].lower() == quien.lower():
        raise ValueError("No te puedes quitar a ti mismo.")
    _b().eliminar("Miembros", [id_miembro])
    _escribio()


def cambiar_rol(id_hogar: str, quien: str, id_miembro: str, rol: str) -> None:
    _exigir_admin(id_hogar, quien)
    _del_hogar_o_error("Miembros", id_hogar, id_miembro)
    _b().actualizar("Miembros", id_miembro, {"rol": rol})
    _escribio()


# ---------------------------------------------------------------- categorías, % y presupuesto
def categorias(id_hogar: str, solo_activas: bool = False) -> pd.DataFrame:
    c = del_hogar("Categorias", id_hogar).sort_values(["orden", "nombre"]).reset_index(drop=True)
    return c[c["activa"]].reset_index(drop=True) if solo_activas else c


def guardar_categorias(id_hogar: str, quien: str, tabla: pd.DataFrame) -> None:
    """Guarda la tabla editada: actualiza las que tienen id, crea las nuevas. No borra: desactiva."""
    _exigir_admin(id_hogar, quien)
    actuales = set(del_hogar("Categorias", id_hogar)["id"])
    nuevas = []
    for i, r in tabla.reset_index(drop=True).iterrows():
        if not str(r.get("nombre", "")).strip():
            continue
        fila = {"nombre": str(r["nombre"]).strip(), "reparto": r.get("reparto") or "porcentaje",
                "presupuesto": float(r.get("presupuesto") or 0), "fijos": r.get("fijos") or "",
                "activa": bool(r.get("activa", True)), "orden": i + 1}
        if r.get("id") in actuales:
            _b().actualizar("Categorias", r["id"], fila)
        else:
            nuevas.append({"id": sheets.nuevo_id(), "id_hogar": id_hogar, **fila})
    if nuevas:
        _b().agregar("Categorias", nuevas)
    _escribio()


def guardar_categoria(id_hogar: str, quien: str, id_categoria: str | None, nombre: str, reparto: str,
                      presupuesto: float, activa: bool = True, fijos: dict[str, float] | None = None) -> str:
    """Crea (id_categoria=None) o edita una categoría. `fijos` en fracción (0–1) y solo con reparto 'fijo'.

    Devuelve el id de la categoría.
    """
    _exigir_admin(id_hogar, quien)
    nombre = str(nombre or "").strip()
    if not nombre:
        raise ValueError("Escribe el nombre de la categoría.")
    if reparto not in REPARTOS:
        raise ValueError("Elige cómo se reparte la categoría.")
    if presupuesto is None or float(presupuesto) < 0:
        raise ValueError("El presupuesto no puede ser negativo.")
    cats = del_hogar("Categorias", id_hogar)
    otras = cats[cats["id"] != id_categoria] if id_categoria else cats
    if (otras["nombre"].astype(str).str.strip().str.lower() == nombre.lower()).any():
        raise ValueError(f"Ya existe una categoría llamada '{nombre}'.")
    fila = {"nombre": nombre, "reparto": reparto, "presupuesto": float(presupuesto), "activa": bool(activa)}
    if reparto == "fijo":
        if not fijos or abs(sum(fijos.values()) - 1) > 0.0001:
            raise ValueError("Los porcentajes fijos deben sumar 100 %.")
        fila["fijos"] = escribir_fijos(fijos)
    if id_categoria:
        _del_hogar_o_error("Categorias", id_hogar, id_categoria)
        _b().actualizar("Categorias", id_categoria, fila)
    else:
        orden = pd.to_numeric(cats["orden"], errors="coerce").max() if not cats.empty else 0
        id_categoria = sheets.nuevo_id()
        _b().agregar("Categorias", [{"id": id_categoria, "id_hogar": id_hogar, "fijos": "", **fila,
                                     "orden": int(0 if pd.isna(orden) else orden) + 1}])
    _escribio()
    return id_categoria


def activar_categoria(id_hogar: str, quien: str, id_categoria: str, activa: bool) -> None:
    """Desactivar oculta la categoría al registrar gastos, pero conserva su historial."""
    _exigir_admin(id_hogar, quien)
    _del_hogar_o_error("Categorias", id_hogar, id_categoria)
    _b().actualizar("Categorias", id_categoria, {"activa": bool(activa)})
    _escribio()


def mover_categoria(id_hogar: str, quien: str, id_categoria: str, paso: int) -> None:
    """Sube (paso=-1) o baja (paso=+1) la categoría en el orden de las pantallas."""
    _exigir_admin(id_hogar, quien)
    ids = categorias(id_hogar)["id"].tolist()
    if id_categoria not in ids:
        raise SinPermiso("Ese registro no es de este hogar.")
    i = ids.index(id_categoria)
    j = i + paso
    if not 0 <= j < len(ids):
        return
    ids[i], ids[j] = ids[j], ids[i]
    for k, cid in enumerate(ids, start=1):   # renumera todo: arregla órdenes repetidos o vacíos
        _b().actualizar("Categorias", cid, {"orden": k})
    _escribio()


def guardar_fijos(id_hogar: str, quien: str, id_categoria: str, partes: dict[str, float]) -> None:
    _exigir_admin(id_hogar, quien)
    _del_hogar_o_error("Categorias", id_hogar, id_categoria)
    _b().actualizar("Categorias", id_categoria, {"fijos": escribir_fijos(partes), "reparto": "fijo"})
    _escribio()


def guardar_porcentajes(id_hogar: str, quien: str, mes: str, partes: dict[str, float]) -> None:
    """Reemplaza los % de ese mes. `partes` en porcentaje (0–100) y deben sumar 100."""
    _exigir_miembro(id_hogar, quien)
    if abs(sum(partes.values()) - 100) > 0.01:
        raise ValueError(f"Los porcentajes suman {sum(partes.values()):g} %, deben sumar 100 %.")
    viejos = del_hogar("Porcentajes", id_hogar)
    ids = viejos.loc[viejos["mes"] == mes, "id"].tolist()
    if ids:
        _b().eliminar("Porcentajes", ids)
    _b().agregar("Porcentajes", [{"id": sheets.nuevo_id(), "id_hogar": id_hogar, "mes": mes, "correo": c,
                                  "porcentaje": v} for c, v in partes.items()])
    _escribio()


def guardar_presupuesto_mes(id_hogar: str, quien: str, mes: str, valores: dict[str, float]) -> None:
    """Presupuesto distinto para un mes (por id de categoría). Un valor igual al de la categoría se borra."""
    _exigir_miembro(id_hogar, quien)
    cats = categorias(id_hogar).set_index("id")["presupuesto"]
    viejos = del_hogar("Presupuestos", id_hogar)
    ids = viejos.loc[viejos["mes"] == mes, "id"].tolist()
    if ids:
        _b().eliminar("Presupuestos", ids)
    filas = [{"id": sheets.nuevo_id(), "id_hogar": id_hogar, "mes": mes, "id_categoria": k, "valor": v}
             for k, v in valores.items() if k in cats.index and abs(float(v) - float(cats[k])) >= 1]
    if filas:
        _b().agregar("Presupuestos", filas)
    _escribio()


# ---------------------------------------------------------------- gastos y pagos
def registrar_gasto(id_hogar: str, quien: str, fecha, id_categoria: str, concepto: str, valor: float,
                    pago: str) -> None:
    _exigir_miembro(id_hogar, quien)
    _del_hogar_o_error("Categorias", id_hogar, id_categoria)
    if not es_miembro(id_hogar, pago):
        raise ValueError("Quien pagó debe ser miembro del hogar.")
    if valor <= 0:
        raise ValueError("El valor debe ser mayor que cero.")
    _b().agregar("Gastos", [{"id": sheets.nuevo_id(), "id_hogar": id_hogar,
                             "fecha": pd.Timestamp(fecha).strftime("%Y-%m-%d"), "id_categoria": id_categoria,
                             "concepto": concepto.strip(), "valor": round(float(valor)), "pago": pago.lower(),
                             "registrado_por": quien.lower(), "registrado_en": sheets.ahora()}])
    _escribio()


def editar_gasto(id_hogar: str, quien: str, id_gasto: str, **cambios) -> None:
    _exigir_miembro(id_hogar, quien)
    _del_hogar_o_error("Gastos", id_hogar, id_gasto)
    if "id_categoria" in cambios:
        _del_hogar_o_error("Categorias", id_hogar, cambios["id_categoria"])
    if "fecha" in cambios:
        cambios["fecha"] = pd.Timestamp(cambios["fecha"]).strftime("%Y-%m-%d")
    if "valor" in cambios and float(cambios["valor"]) <= 0:
        raise ValueError("El valor debe ser mayor que cero.")
    _b().actualizar("Gastos", id_gasto, cambios)
    _escribio()


def eliminar_gasto(id_hogar: str, quien: str, id_gasto: str) -> None:
    _exigir_miembro(id_hogar, quien)
    _del_hogar_o_error("Gastos", id_hogar, id_gasto)
    _b().eliminar("Gastos", [id_gasto])
    _escribio()


def registrar_pago(id_hogar: str, quien: str, fecha, de: str, para: str, valor: float, nota: str = "") -> None:
    _exigir_miembro(id_hogar, quien)
    if de == para or not (es_miembro(id_hogar, de) and es_miembro(id_hogar, para)):
        raise ValueError("El pago debe ser entre dos miembros distintos del hogar.")
    if valor <= 0:
        raise ValueError("El valor debe ser mayor que cero.")
    _b().agregar("Pagos", [{"id": sheets.nuevo_id(), "id_hogar": id_hogar,
                            "fecha": pd.Timestamp(fecha).strftime("%Y-%m-%d"), "de": de, "para": para,
                            "valor": round(float(valor)), "nota": nota.strip(), "registrado_por": quien.lower(),
                            "registrado_en": sheets.ahora()}])
    _escribio()


def eliminar_pago(id_hogar: str, quien: str, id_pago: str) -> None:
    _exigir_miembro(id_hogar, quien)
    _del_hogar_o_error("Pagos", id_hogar, id_pago)
    _b().eliminar("Pagos", [id_pago])
    _escribio()
