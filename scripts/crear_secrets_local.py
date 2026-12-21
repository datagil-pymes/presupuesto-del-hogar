"""Crea .streamlit/secrets.toml para probar en local (modo PRESUPUESTO_LOCAL_CORREO, sin login de Google).

Copia tal cual el bloque [gcp_service_account] del secrets.toml de Cuentas Claras (no lo imprime) y agrega
[acceso] y [sheet]. No sobrescribe un secrets.toml que ya exista.

Uso (desde la carpeta del proyecto):
    python scripts/crear_secrets_local.py ID_DEL_SHEET tu@gmail.com
"""
import sys
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ORIGEN = RAIZ.parent / "Cuentas-claras" / ".streamlit" / "secrets.toml"
DESTINO = RAIZ / ".streamlit" / "secrets.toml"


def bloque(texto: str, seccion: str) -> str:
    """Las líneas de [seccion] hasta el siguiente encabezado, copiadas sin tocar (la llave queda igual)."""
    out, dentro = [], False
    for linea in texto.splitlines():
        if linea.strip().startswith("["):
            if dentro:
                break
            dentro = linea.strip() == f"[{seccion}]"
        if dentro:
            out.append(linea)
    return "\n".join(out).strip()


def main():
    if len(sys.argv) < 3:
        sys.exit("Uso: python scripts/crear_secrets_local.py ID_DEL_SHEET tu@gmail.com")
    sheet_id, admin = sys.argv[1].strip(), sys.argv[2].strip().lower()
    if DESTINO.exists():
        sys.exit(f"Ya existe {DESTINO}. Bórralo o edítalo a mano si quieres rehacerlo.")
    if not ORIGEN.exists():
        sys.exit(f"No encontré {ORIGEN}.")
    texto = ORIGEN.read_text(encoding="utf-8-sig")
    gcp = bloque(texto, "gcp_service_account")
    if not gcp:
        sys.exit("El secrets.toml de Cuentas Claras no tiene [gcp_service_account].")
    contenido = (f'[acceso]\nadministradores = ["{admin}"]\n\n[sheet]\nid = "{sheet_id}"\n\n{gcp}\n')
    datos = tomllib.loads(contenido)          # valida antes de escribir
    correo_sa = datos["gcp_service_account"].get("client_email", "?")
    DESTINO.parent.mkdir(exist_ok=True)
    DESTINO.write_text(contenido, encoding="utf-8")
    print(f"Creado {DESTINO}")
    print(f"Cuenta de servicio: {correo_sa}  ← el Sheet debe estar compartido con este correo como Editor.")


if __name__ == "__main__":
    main()
