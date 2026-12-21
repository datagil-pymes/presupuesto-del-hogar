# Decisiones — Presupuesto del hogar

- **Origen (2026-12-20):** Excel "Presupuesto casa Christian y Laura" convertido en app multiusuario. Christian
  eligió: nombre `presupuesto-del-hogar`, solo correos invitados, varios miembros por hogar desde la v1 y un
  Google Sheet central que él crea y comparte con la cuenta de servicio de Datágil.
- **Login:** `st.login` (OIDC de Google), solo correo y nombre. Acceso: administradores de `secrets [acceso]`
  (pueden crear hogares) + cualquier correo invitado a un hogar. Además, mientras la app esté en modo "Prueba"
  en Google, solo entran los "usuarios de prueba".
- **Datos:** un Sheet central, una hoja por tabla; cada fila lleva `id_hogar`. `core/datos.py` filtra por hogar
  en toda lectura y valida membresía en toda escritura; un id que llega de la interfaz se comprueba contra el
  hogar antes de usarlo. Categorías no se borran (se desactivan) para no perder historial.
- **Reparto por categoría:** `porcentaje` (según % del mes de cada miembro; si un mes no tiene, hereda el último
  guardado; si no hay ninguno, partes iguales), `iguales` (cuota del Fideicomiso) y `fijo` (% fijo por persona).
- **Cuadre:** saldo = pagó − le tocaba + pagos enviados − pagos recibidos; "Para quedar a paz y salvo" usa la
  simplificación voraz de Cuentas Claras (mayor deudor con mayor acreedor).
- **Presupuesto:** el de la categoría, salvo que ese mes tenga uno distinto (hoja Presupuestos). Estados: Bien
  (<80 %), Cuidado (80–99 %), Completo (100 %, normal en arriendo y cuota), Pasado (>100 %).
- **Cuota de Sheets:** lecturas con caché de 60 s invalidada en cada escritura (`sheets.tocar()`).
- **Modo demo:** `PRESUPUESTO_DEMO=1` sin `[auth]` usa datos en memoria (core/demo.py) para probar sin Google.
