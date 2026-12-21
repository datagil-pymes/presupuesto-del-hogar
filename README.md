# Presupuesto del hogar · Datágil

App Streamlit para llevar los gastos de una casa entre varias personas: presupuesto mensual por categoría,
aportes por porcentaje y quién le debe a quién. Login con Google; entran solo los correos invitados.

## Correr
```powershell
& "$HOME\.venvs\datagil\Scripts\Activate.ps1"
pip install -r requirements.txt
streamlit run app.py                                  # con .streamlit/secrets.toml (docs/GUIA_GOOGLE.md)
$env:PRESUPUESTO_LOCAL_CORREO="tu@gmail.com,otra@gmail.com"; streamlit run app.py   # tu Sheet, sin login
$env:PRESUPUESTO_DEMO="1"; streamlit run app.py      # demo en memoria, sin Google ni Sheet
python -m pytest                                      # pruebas
```

## Estructura
```
app.py                 login, acceso por invitación, selector de hogar y menú
paginas/               inicio, registrar, movimientos, presupuesto, cuadre, resumen, ajustes, crear_hogar
core/reparto.py        lógica pura: % del mes, partes iguales, % fijo, cuadre, deudas simplificadas, presupuesto
core/datos.py          operaciones del hogar con control de permisos (miembro / administrador)
core/sheets.py         Google Sheet central o memoria (demo y pruebas), con caché
core/sesion.py         usuario (st.login), administradores, contexto de la página
core/estilos.py, ui.py diseño Datágil (mismo de Cuentas Claras)
docs/GUIA_GOOGLE.md    cómo crear el cliente OAuth y el Sheet
docs/DECISIONES.md     por qué está hecho así
```
