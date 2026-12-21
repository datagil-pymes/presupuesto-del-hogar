"""Operaciones del hogar sobre el almacenamiento, siempre filtradas por el hogar activo.

Regla de seguridad: toda lectura pasa por `del_hogar()` y toda escritura valida que el usuario sea
miembro (o administrador para cambiar miembros y categorías). Un id que llega de la interfaz nunca
se usa sin comprobar que pertenece al hogar.
"""
from __future__ import annotations

import pandas as pd

from core import sheets
from datetime import date

from core.reparto import (REPARTOS, es_mes, escribir_fijos, mes_de, mes_gasto, porcentajes_detalle,
                          presupuesto_categoria, sumar_meses)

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


def mes_actual() -> str:
    return date.today().strftime("%Y-%m")


def gastos(id_hogar: str) -> pd.DataFrame:
    """Gastos del hogar. La columna `mes` siempre queda llena: la elegida o, si no hay, la de la fecha."""
    g = del_hogar("Gastos", id_hogar)
    g["fecha"] = pd.to_datetime(g["fecha"], errors="coerce")
    g = g.dropna(subset=["fecha"])
    g["mes"] = g.apply(mes_gasto, axis=1) if not g.empty else pd.Series(dtype=str)
    return g.sort_values("fecha", ascending=False).reset_index(drop=True)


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
                                 "presupuesto": v, "fijos": "", "activa": True, "orden": i + 1,
                                 "desde": mes_actual(), "hasta": ""}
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
    """Categorías del hogar en orden. Las antiguas sin 'desde' existen desde el mes en que se creó el hogar."""
    c = del_hogar("Categorias", id_hogar).sort_values(["orden", "nombre"]).reset_index(drop=True)
    if not c.empty and not c["desde"].map(es_mes).all():
        hog = sheets.leer("Hogares")
        creado = hog.loc[hog["id"] == id_hogar, "creado_en"]
        inicio = str(creado.iloc[0])[:7] if not creado.empty else ""
        if es_mes(inicio):
            c["desde"] = c["desde"].where(c["desde"].map(es_mes), inicio)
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
                      presupuesto: float, activa: bool = True, fijos: dict[str, float] | None = None,
                      desde: str | None = None, mes_cambio: str | None = None) -> str:
    """Crea (id_categoria=None) o edita una categoría. `fijos` en fracción (0–1) y solo con reparto 'fijo'.

    - Nueva: existe desde `desde` (por defecto el mes actual); antes de ese mes no aparece.
    - Existente: un presupuesto distinto se guarda como cambio "desde `mes_cambio`" (por defecto el mes actual),
      así los meses anteriores conservan su presupuesto.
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
    fila = {"nombre": nombre, "reparto": reparto, "activa": bool(activa)}
    if reparto == "fijo":
        if not fijos or abs(sum(fijos.values()) - 1) > 0.0001:
            raise ValueError("Los porcentajes fijos deben sumar 100 %.")
        fila["fijos"] = escribir_fijos(fijos)
    if id_categoria:
        actual = _del_hogar_o_error("Categorias", id_hogar, id_categoria)
        if bool(activa) != bool(actual["activa"]):
            fila["hasta"] = "" if activa else sumar_meses(mes_actual(), -1)
        _b().actualizar("Categorias", id_categoria, fila)
        _escribio()
        guardar_presupuesto(id_hogar, quien, mes_cambio or mes_actual(), {id_categoria: float(presupuesto)}, "desde")
    else:
        desde = desde or mes_actual()
        if not es_mes(desde):
            raise ValueError("Elige desde qué mes existe la categoría.")
        orden = pd.to_numeric(cats["orden"], errors="coerce").max() if not cats.empty else 0
        id_categoria = sheets.nuevo_id()
        _b().agregar("Categorias", [{"id": id_categoria, "id_hogar": id_hogar, "fijos": "", **fila,
                                     "presupuesto": float(presupuesto), "desde": desde, "hasta": "",
                                     "orden": int(0 if pd.isna(orden) else orden) + 1}])
        _escribio()
    return id_categoria


def activar_categoria(id_hogar: str, quien: str, id_categoria: str, activa: bool) -> None:
    """Desactivar: deja de existir desde este mes (no aparece al registrar ni en el presupuesto de este mes en
    adelante), pero los meses anteriores la conservan con su historial. Activar: vuelve a existir."""
    _exigir_admin(id_hogar, quien)
    _del_hogar_o_error("Categorias", id_hogar, id_categoria)
    _b().actualizar("Categorias", id_categoria,
                    {"activa": bool(activa), "hasta": "" if activa else sumar_meses(mes_actual(), -1)})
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


def guardar_porcentajes(id_hogar: str, quien: str, mes: str, partes: dict[str, float],
                        alcance: str = "desde") -> None:
    """Guarda el % de cada miembro (0–100, deben sumar 100) para `mes`. Los meses anteriores nunca cambian.

    alcance='desde': vale para `mes` y TODOS los siguientes; borra los % guardados en meses posteriores.
    alcance='mes'  : vale solo para `mes`; el mes siguiente conserva el % que traía (se guarda explícito).
    """
    _exigir_miembro(id_hogar, quien)
    if alcance not in ("desde", "mes"):
        raise ValueError("Alcance inválido.")
    if not es_mes(mes):
        raise ValueError("Mes inválido.")
    if any(float(v) < 0 for v in partes.values()):
        raise ValueError("Ningún porcentaje puede ser negativo.")
    if abs(sum(partes.values()) - 100) > 0.01:
        raise ValueError(f"Los porcentajes suman {sum(partes.values()):g} %, deben sumar 100 %.")
    viejos = del_hogar("Porcentajes", id_hogar)
    correos = list(partes)
    nuevas = [{"id": sheets.nuevo_id(), "id_hogar": id_hogar, "mes": mes, "correo": c, "porcentaje": float(v)}
              for c, v in partes.items()]
    if alcance == "desde":
        borrar = viejos.loc[viejos["mes"] >= mes, "id"].tolist()
    else:
        borrar = viejos.loc[viejos["mes"] == mes, "id"].tolist()
        siguiente = sumar_meses(mes, 1)
        if viejos[viejos["mes"] == siguiente].empty:          # el mes siguiente sigue con lo que traía
            antes, _ = porcentajes_detalle(viejos, correos, siguiente)
            nuevas += [{"id": sheets.nuevo_id(), "id_hogar": id_hogar, "mes": siguiente, "correo": c,
                        "porcentaje": round(v * 100, 4)} for c, v in antes.items()]
    if borrar:
        _b().eliminar("Porcentajes", borrar)
    _b().agregar("Porcentajes", nuevas)
    _escribio()


def eliminar_porcentajes(id_hogar: str, quien: str, mes: str) -> None:
    """Borra los % guardados de `mes`: ese mes vuelve a heredar los del último mes anterior guardado."""
    _exigir_miembro(id_hogar, quien)
    ids = del_hogar("Porcentajes", id_hogar).query("mes == @mes")["id"].tolist()
    if ids:
        _b().eliminar("Porcentajes", ids)
        _escribio()


def guardar_presupuesto(id_hogar: str, quien: str, mes: str, valores: dict[str, float],
                        alcance: str = "desde") -> None:
    """Cambia el presupuesto de varias categorías (por id) a partir de `mes`. Nunca toca meses anteriores.

    alcance='desde': vale para `mes` y los siguientes (hasta que otro cambio posterior diga otra cosa).
    alcance='mes'  : vale solo para `mes`; el mes siguiente vuelve al valor que traía.
    Si el valor nuevo es igual al que ya tendría ese mes, no se guarda nada.
    """
    _exigir_miembro(id_hogar, quien)
    if alcance not in ("desde", "mes"):
        raise ValueError("Alcance inválido.")
    if not es_mes(mes):
        raise ValueError("Mes inválido.")
    cats = categorias(id_hogar).set_index("id", drop=False)
    pres = del_hogar("Presupuestos", id_hogar)
    pres["alcance"] = pres["alcance"].astype(str).str.strip().replace("", "mes")
    borrar, nuevas = [], []
    for k, v in valores.items():
        if k not in cats.index:
            continue
        v = float(v or 0)
        if v < 0:
            raise ValueError("El presupuesto no puede ser negativo.")
        del_mes = pres[(pres["id_categoria"] == k) & (pres["mes"] == mes)]
        if alcance == "mes":
            borrar += del_mes.loc[del_mes["alcance"] == "mes", "id"].tolist()
            restante = pres[~pres["id"].isin(borrar)]
            sin_cambio = presupuesto_categoria(cats.loc[k], restante[restante["alcance"] == "desde"], mes)
        else:
            borrar += del_mes["id"].tolist()   # un "desde" en este mes reemplaza todo lo de este mes
            restante = pres[~pres["id"].isin(borrar)]
            sin_cambio = presupuesto_categoria(cats.loc[k], restante, mes, ignorar_mes=True)
        if abs(v - sin_cambio) >= 1:
            nuevas.append({"id": sheets.nuevo_id(), "id_hogar": id_hogar, "mes": mes, "id_categoria": k,
                           "valor": v, "alcance": alcance})
    if borrar:
        _b().eliminar("Presupuestos", borrar)
    if nuevas:
        _b().agregar("Presupuestos", nuevas)
    if borrar or nuevas:
        _escribio()


def guardar_presupuesto_mes(id_hogar: str, quien: str, mes: str, valores: dict[str, float]) -> None:
    """Presupuesto distinto solo para `mes` (compatibilidad)."""
    guardar_presupuesto(id_hogar, quien, mes, valores, "mes")


# ---------------------------------------------------------------- gastos y pagos
def registrar_gasto(id_hogar: str, quien: str, fecha, id_categoria: str, concepto: str, valor: float,
                    pago: str, mes: str | None = None) -> None:
    """`mes`: mes al que corresponde el gasto (ej. la cuota de diciembre pagada el 30 de noviembre).
    Si no se indica, es el mes de la fecha de pago."""
    _exigir_miembro(id_hogar, quien)
    _del_hogar_o_error("Categorias", id_hogar, id_categoria)
    if not es_miembro(id_hogar, pago):
        raise ValueError("Quien pagó debe ser miembro del hogar.")
    if valor <= 0:
        raise ValueError("El valor debe ser mayor que cero.")
    if mes and not es_mes(mes):
        raise ValueError("El mes al que corresponde no es válido.")
    _b().agregar("Gastos", [{"id": sheets.nuevo_id(), "id_hogar": id_hogar, "mes": mes or mes_de(fecha),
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
    if "mes" in cambios and cambios["mes"] and not es_mes(cambios["mes"]):
        raise ValueError("El mes al que corresponde no es válido.")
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
