# Controles propios del sistema de asistencia A&B

Estos controles salen de los requisitos del proyecto (`ESPECIFICACION.md` y `memoria/`). Son los que un estándar genérico no cubre. Si un requisito cambia, la fuente de verdad es la especificación vigente; si algo aquí la contradice, pregunta.

## 1. Registros de asistencia inmutables

Los registros son evidencia laboral (LFT arts. 804 y 805). Si se pudieran editar, perderían su valor.

- La tabla de checadas es **solo de inserción**: la cuenta de la app en PostgreSQL no tiene `UPDATE` ni `DELETE` sobre ella (`REVOKE`), y un trigger lo impide aunque alguien use otra cuenta.
- Las correcciones van en una tabla aparte (registro original, valor corregido, administrador, fecha, motivo obligatorio). El reporte muestra el valor vigente y marca que hubo corrección.
- La hora de cada checada la pone **el servidor** (`timezone.now()`), nunca el celular. Lo que mande el celular se guarda, como mucho, como dato informativo.
- Las transiciones de estado (entrada → comida → regreso → salida) se validan en el servidor; un estado inválido se rechaza aunque el botón no debería haberlo permitido.
- Protege contra doble envío (doble toque o reintento de red): idempotencia por id de solicitud o una ventana mínima entre checadas del mismo empleado.

## 2. Celulares del puesto (dispositivo como credencial)

Los empleados no tienen contraseña; **el celular activado es la credencial** del lado del empleado.

- Cada celular se activa una sola vez con un código de un solo uso, de vida corta, generado por un administrador.
- La activación deja un token aleatorio largo (`secrets.token_urlsafe(32)` o más) en una cookie `HttpOnly`, `Secure`, `SameSite=Strict`. En la base solo se guarda su **hash**.
- El token queda ligado a un puesto; el servidor deriva el puesto del token, nunca de un parámetro enviado.
- Revocación inmediata desde el panel (celular perdido o robado), además de revocar su llave de WireGuard.
- Los endpoints del celular solo aceptan peticiones con token válido; sin token, 401 sin detalles.

## 3. Identificación por nombre escrito

El empleado escribe su nombre a mano, sin sugerencias (decisión D-009). Riesgos: suplantación y enumeración de nombres.

- La normalización (mayúsculas, acentos, espacios, orden de palabras) va en **una sola función** del dominio, con pruebas, y se usa igual al guardar empleados y al buscarlos.
- La búsqueda del celular no devuelve listas ni coincidencias parciales: solo "encontrado" (con el nombre para confirmar) o "no encontrado".
- Rate limiting por dispositivo en búsquedas fallidas, y cada una se registra (sin guardar el texto completo si contiene datos personales).
- La búsqueda con sugerencias es **solo del panel de administración** y exige sesión de administrador.
- Solo se aceptan empleados activos (no dados de baja); para los homónimos, aplica la regla vigente de la especificación.
- El PIN está pendiente: diseña la identificación como una pieza reemplazable para poder agregarlo sin rehacer el flujo.

## 4. Exportación cifrada (AES-256) y contraseña mensual

- **Excel:** cifrado nativo de Office (ECMA-376 Agile). Con una librería reconocida (p. ej. `msoffcrypto-tool`), **verifica en una prueba** que el archivo resultante use AES-256, no lo supongas.
- **PDF:** AES-256 del estándar PDF (revisión 6), p. ej. `pikepdf.Encryption(..., R=6)`. Verifícalo también en una prueba.
- La **contraseña mensual** se genera con `secrets` (longitud y alfabeto suficientes), se muestra **una sola vez** al administrador y **no se guarda en texto plano** ni aparece en logs, bitácora, nombres de archivo, URLs ni en la memoria de Obsidian.
- Los archivos temporales sin cifrar se crean en memoria o en un directorio privado y se eliminan siempre (`finally`). Nunca se sirve un archivo sin cifrar.
- La exportación exige que antes se cumpla la verificación obligatoria (1 min, recorrido completo, anomalías revisadas, confirmación). **Esto se valida en el servidor**: el botón deshabilitado en el navegador no basta.
- Los valores que empiezan con `=`, `+`, `-`, `@` se escapan en el Excel (inyección de fórmulas).

## 5. Fechas, horas y zonas horarias

México tiene varias zonas horarias (centro, sureste/Quintana Roo, Pacífico, noroeste/Baja California, Sonora sin horario de verano) y algunas ciudades fronterizas sí cambian de horario.

- Guarda todo en UTC (`USE_TZ = True`).
- Cada puesto tiene su zona horaria IANA (p. ej. `America/Mexico_City`, `America/Cancun`, `America/Hermosillo`, `America/Tijuana`).
- Retardos, faltas, cierre del día y reportes mensuales se calculan en la **zona del puesto**, no en la del servidor.
- Pruebas obligatorias en los bordes: tolerancia (minuto 15 a tiempo, minuto 16 retardo con la configuración actual), domingo, cambio de mes, empleados en zonas distintas.

## 6. Reglas configurables

Tolerancia, días laborales, festivos, regla de comida y forma de identificación se leen de configuración (base de datos con auditoría de cambios), con valores por defecto iguales a la especificación vigente. Un cambio de configuración no altera retroactivamente los registros ya validados.

## 7. Conservación y borrado

- Cada documento conserva su fecha límite: baja del empleado + 1 año.
- Nada se borra antes de esa fecha. El proceso de depuración es explícito, registrado en la bitácora y, mientras no se decida lo contrario, requiere confirmación de un administrador.
- Los respaldos (al Dell) van cifrados y se prueba restaurarlos.

## 8. Datos personales

- Mínimo necesario: nombre, puesto, horario, checadas y ubicación (si se aprueba).
- La ubicación requiere aviso de privacidad (LFPDPPP); trátala como dato sensible: no aparece en logs y solo la ven los administradores.
- Nunca datos reales de empleados en pruebas, fixtures, capturas ni en la memoria de Obsidian: usa datos ficticios.

## 9. Infraestructura y red

- Todo servicio (app, PostgreSQL, Coolify, wg-easy, SSH) escucha **solo dentro de la VPN**; en el firewall del VPS el único puerto abierto a internet es el de WireGuard (UDP).
- PostgreSQL nunca expuesto, ni siquiera dentro de la VPN: solo en la red interna de Docker.
- HTTPS con certificado válido aunque se acceda por VPN (la PWA lo exige). Propuesta: un dominio propio con certificado obtenido por desafío DNS evita instalar una CA propia en cada celular.
- Cambios en el VPS, Coolify, WireGuard o DNS solo con autorización explícita del usuario.
- Las llaves de WireGuard y las variables de entorno de producción nunca entran al repositorio.
