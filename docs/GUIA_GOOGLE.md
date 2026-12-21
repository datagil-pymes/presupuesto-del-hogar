# Configurar Google: login y Sheet (una sola vez, ~15 minutos)

## 1. El Google Sheet
1. Crea un Google Sheet vacío llamado **Presupuesto del hogar · Datos** (con tu cuenta personal).
2. **Compartir** → agrega `datagil1@datagil.iam.gserviceaccount.com` como **Editor** (desmarca "Notificar").
3. Copia el ID de la URL (lo que va entre `/d/` y `/edit`) y pégalo en `[sheet] id` de `secrets.toml`.
4. No crees hojas: la app crea Hogares, Miembros, Categorias, Porcentajes, Presupuestos, Gastos y Pagos la primera vez.

## 1b. Probar con el Sheet antes de crear el login (modo local)
En `secrets.toml` pon solo `[acceso]`, `[sheet]` y `[gcp_service_account]` (sin `[auth]`) y corre:
```powershell
$env:PRESUPUESTO_LOCAL_CORREO="christianrdo29@gmail.com,correo.de.laura@gmail.com"; streamlit run app.py
```
En la barra lateral eliges con qué correo "entras". El primero debe estar en `administradores`.
Es solo para tu PC: nunca pongas esa variable en Streamlit Cloud.

## 2. El login con Google (cliente OAuth)
En https://console.cloud.google.com, con el proyecto **datagil** (el mismo de la cuenta de servicio):

1. **Google Auth Platform → Descripción general → Comenzar** (o "Pantalla de consentimiento de OAuth").
   - Nombre de la app: `Presupuesto del hogar` · correo de asistencia: el tuyo.
   - Público: **Externo** · información de contacto: tu correo. Acepta y crea.
2. **Público → Usuarios de prueba → Agregar usuarios**: tu correo, el de Laura y el de cada persona que vayas a
   invitar. Mientras la app esté en modo "Prueba", Google solo deja entrar a esos correos (una segunda
   barrera además de la invitación dentro de la app).
3. **Clientes → Crear cliente**:
   - Tipo: **Aplicación web** · nombre: `presupuesto-del-hogar`.
   - **URI de redireccionamiento autorizados**: `http://localhost:8501/oauth2callback`
     (cuando la publiques en Streamlit Cloud agregas también `https://<tu-app>.streamlit.app/oauth2callback`).
   - Crear → copia el **ID de cliente** y el **Secreto del cliente** a `[auth]` de `secrets.toml`.
4. Genera el `cookie_secret`:
   ```powershell
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

La app solo pide correo y nombre (`openid`, `email`, `profile`): Google no exige verificación para eso.

## 3. Probar
```powershell
cd "C:\Users\chris\OneDrive\VSC\DatagilProyects\presupuesto-del-hogar"
& "$HOME\.venvs\datagil\Scripts\Activate.ps1"
pip install -r requirements.txt
streamlit run app.py
```
Entra con Google → **Crear hogar** → en **Miembros y categorías** invita a Laura con su correo de Google.

## Errores comunes
- `redirect_uri_mismatch`: la URI del paso 2.3 no es idéntica a `redirect_uri` de secrets (puerto, `http`/`https`, barra final).
- `Access blocked: app has not completed verification`: ese correo no está en **Usuarios de prueba**.
- "Aún no tienes invitación": el correo entró a Google pero nadie lo invitó en la app (o no está en `administradores`).
