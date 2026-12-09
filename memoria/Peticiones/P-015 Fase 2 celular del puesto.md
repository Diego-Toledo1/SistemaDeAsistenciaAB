---
tipo: peticion
id: P-015
estado: hecha
creada: 2026-11-27
actualizada: 2026-12-09
aprobado_jefe: false
---

# P-015: Fase 2, el celular del puesto de punta a punta

## Versión vigente

- **Activación del celular:** el administrador genera un código de un solo uso y vida corta para un puesto; el celular lo escribe una vez y recibe una credencial larga (cookie `HttpOnly` + `Secure`, en la base solo el hash). Se puede revocar.
- **Servicio de checadas:** reconoce el nombre entre empleados activos, calcula el botón que toca, hora del servidor y fecha local del puesto, idempotencia (`id_solicitud`), bloqueo contra dos celulares a la vez, ubicación si hay permiso, límite de intentos de nombre por celular.
- **Pantallas del empleado:** nombre → su nombre en grande con un solo botón → confirmación con hora, sonido y vibración → vuelve al inicio. Plantillas de Django y JS mínimo.
- **PWA:** manifiesto, ícono y service worker mínimo (instalación, sin modo sin conexión).
- **Otro puesto:** se permite checar en un celular de otro puesto; se registra con el puesto donde checó e incidencia "checó fuera de su puesto" (D-028).
- **Homónimos:** desempate por el puesto del celular; si siguen empatados, "Pide ayuda al administrador" y no se registra nada (D-029).
- **Sin internet:** no se registra; mensaje grande para intentar otra vez (D-030).
- **Códigos de activación:** (2026-12-09: ahora desde la sección Celulares del panel, D-127) pantalla mínima en el admin de Django, auditada en la bitácora (D-031).
- Fuera de alcance: panel del administrador (salvo códigos y revocación), reportes y exportación, despliegue en Vultr, HTTPS real.
- Claude muestra el plan detallado y espera la aprobación antes de crear archivos.

## Plan detallado (aprobado 2026-11-27)

Avance: casilla marcada, hecho; casilla vacía, pendiente.

**1. Dominio** (`src/asistencia/dominio/`, sin BD, pruebas en los bordes)
- [x] `identificacion.py`: `resolver_empleado(candidatos, puesto_celular)` → encontrado / no encontrado / homónimo (D-029). Reutiliza `normalizar_nombre`.
- [x] `evaluacion.py`: incidencia `FUERA_DE_PUESTO` (D-028); `Checada` del dominio lleva `fuera_de_puesto`.

**2. Celulares** (`dispositivos/`)
- [x] `servicios.py`: `generar_codigo` (8 caracteres sin 0/O ni 1/I, 15 min, un solo uso, `secrets`, solo hash), `activar` (token de 256 bits), `revocar`.
- [x] Validación del celular: cookie `asistencia_celular` (`HttpOnly`, `Secure`, `SameSite=Strict`); se busca el hash; revocado = rechazado. Sin celular válido solo se ve la pantalla de activación; las rutas JSON responden 401 sin detalles.
- [x] Admin de Django: "Generar código" por puesto (el código se muestra una sola vez, sin guardarlo en mensajes ni sesión) y acción "Revocar celular". Todo a la bitácora (sin el código).

**3. Checadas** (`registros/servicios.py`)
- [x] `registrar_checada(dispositivo, ficha, tipo_esperado, id_solicitud, ubicación)` en una transacción; `SELECT … FOR UPDATE` sobre el empleado; `validar_checada`; hora del servidor; fecha local del puesto del celular.
- [x] Idempotencia: el mismo `id_solicitud` devuelve la misma checada.
- [x] El celular manda el tipo que mostró; si ya toca otro → "La pantalla estaba desactualizada".
- [x] La checada guarda `fuera_de_puesto` (campo nuevo, migración) al momento de checar.
- [x] Límite de intentos: 20 nombres no encontrados por celular en 10 min lo bloquean 2 min (D-043, configurable), en la tabla `LimiteIntentos` (`seguridad.limites`), que funciona con varios procesos; también para los códigos de activación (por IP). No se guarda el texto escrito.

**4. Pantallas del empleado** (plantillas de Django + JS mínimo, sin dependencias nuevas; app `asistencia.celular`)
- [x] Pantalla 1: nombre a mano (sin autocompletar) + "Continuar".
- [x] Pantalla 2: nombre en grande + un solo botón de color + "No soy yo". Si no toca nada: "Tu jornada de hoy ya terminó". Vuelve sola al inicio a los 30 s.
- [x] Pantalla 3: "ENTRADA REGISTRADA 07:02", sonido (Web Audio) y vibración; vuelve sola a los 5 s.
- [x] Errores grandes: nombre no encontrado (regresa con el nombre para corregirlo), homónimo, sin conexión (D-030), demasiados intentos.
- [x] Ubicación solo al checar; sin permiso se registra igual.
- [x] Diseño técnico: una página + `fetch` a `/celular/api/identificar/` y `/celular/api/checar/`. Entre pantalla 1 y 2 viaja una "ficha" firmada (celular + empleado, vence en 2 min), para que la ruta de checar no sirva para adivinar nombres. CSRF por cabecera (token en una etiqueta meta).

**5. PWA**
- [x] `manifest.webmanifest`, íconos y service worker mínimo bajo `/celular/` (no guarda checadas; solo una página de "Sin conexión" si se abre sin internet).

**6. Seguridad y pruebas**
- [x] CSRF, `Cache-Control: no-store`, CSP estricta en las pantallas del celular, `Permissions-Policy` (solo geolocalización).
- [x] Pruebas de integración: activación (vencido, usado, incorrecto, revocado), checadas (secuencia, idempotencia, homónimos, otro puesto, límite, hora del servidor), acceso sin activar.
- [x] Pruebas de vistas con el cliente de Django; ruff, mypy, `pip-audit`, `check --deploy`.

**7. Al terminar**
- [x] `README.md`, `ESPECIFICACION.md` y memoria.

**Riesgos conocidos**
- Sin HTTPS no funcionan la cookie `Secure` ni el service worker en el celular; en desarrollo se usa `localhost`. La prueba real en un celular espera al dominio y certificado (P-010).
- El límite de intentos frena a quien prueba nombres, pero no reemplaza un PIN (pendiente).
- El segundo factor del admin ya existe (D-034); su clave se guarda sin cifrar en la base.
- En producción hará falta servir los archivos estáticos (íconos, JS, CSS); va con el despliegue.

Relacionadas: [[P-001 Registro de entrada, comida y salida]], [[P-002 Identificación del empleado]], [[P-010 Infraestructura y acceso privado]], [[P-014 Fase 1 estructura y modelo de datos]]

## Historial

- **2026-11-27** Petición original: "definamos la fase 2". Claude propuso el alcance (activación, servicio de checadas, pantallas del empleado, PWA) y el usuario eligió las cuatro opciones recomendadas: otro puesto se permite y se marca, homónimos por puesto, sin internet no se registra, códigos desde el admin de Django.
- **2026-11-27** El usuario aprobó el plan detallado (dominio, celulares, checadas, pantallas, PWA, pruebas). Empieza la implementación.
- **2026-11-27** Se guardó el plan detallado en esta nota. Hecho: parte 1 (dominio). Se pausó la implementación a petición del usuario para cerrar la sesión.
- **2026-11-30** Hecha la parte 2 (celulares), con un agente revisor a petición del usuario. Detalles técnicos: código con HMAC (llave del servidor) en vez de hash simple; la cookie se renueva al abrir el inicio; nombre automático "Celular N"; `DJANGO_ADMIN_RUTA` es obligatoria fuera de desarrollo. Pantalla de inicio provisional hasta la parte 4.
- **2026-11-30** Notas del revisor para lo que sigue. Parte 3: releer y bloquear el dispositivo dentro de la transacción de la checada; detrás del proxy `REMOTE_ADDR` es la IP del proxy, así que un límite por IP sería global. Parte 4: deshabilitar el botón al activar (el doble toque puede gastar el código) y tratar 401 y 403 igual en el JS.
- **2026-11-30** El usuario pidió resolver los riesgos antes del commit y respondió D-032 a D-039. Implementado en `asistencia.seguridad` (límites y segundo factor), `comun/ip.py` y una prueba de concurrencia real. El revisor encontró una carrera que podía dejar una cuenta sin segundo factor; corregida con prueba.
- **2026-11-30** Cambio: antes la espera propia de `django-otp`, ahora D-033 más tope diario (D-040; motivo: la espera contradecía D-033 y rechazaba códigos correctos). El usuario consideró primero conservarla y después eligió el tope diario.
- **2026-11-30** Implementada la parte 3 (`registros/servicios.py`, campo `fuera_de_puesto`), revisada por un revisor independiente (sin impedimentos; hallazgos técnicos corregidos); el usuario decidió D-043 a D-046, ya aplicadas. Verificación final sin impedimentos; confirmada en git y subida a GitHub el 2026-11-30. Cambio técnico respecto del plan: el límite de nombres usa `seguridad.limites` en lugar de la tabla `IntentoFallido`. La idempotencia se comprueba antes del vencimiento de la ficha, para que un reintento tardío confirme lo registrado.
- **2026-11-30** Diseño navegable de las pantallas (parte 4) en `diseno/pantallas-empleado.html`, con 20 vistas; en espera de aprobación. Hallazgo de diseño: si la señal se corta después de enviar, "no se registró" puede ser falso; se propone "No pudimos confirmar tu registro" y reintentar con la misma solicitud (precisa D-030). El texto del botón y la confirmación se propone sin mayúsculas sostenidas; en el plan estaba en mayúsculas.
- **2026-11-30** El usuario aprobó el diseño de las pantallas con cambios: negro y rojo, título de la empresa y hora con a.m. y p.m. (D-048, D-049). Aplicados en `diseno/pantallas-empleado.html`: rojo al empezar a trabajar, negro al dejar de hacerlo, amarillo solo para avisos. Verificado con Playwright: 414 comprobaciones en cinco tamaños de pantalla.
- **2026-11-30** Parte 4 (pantallas del empleado) programada; las cifras de esta línea son de antes de la revisión. Archivos: `celular/api.py`, `urls.py`, `views.py`, `forms.py`, plantillas, `static/celular/celular.css` y `celular.js`; pruebas `tests/integracion/test_pantallas.py` y `tests/navegador/` (`correr.sh`, `sembrar.py`, `pantallas.cjs`). Pytest: 438 passed in 14.08s. Navegador: 101 comprobaciones, 0 fallos, en una base temporal que se borra sola. ruff y mypy sin errores.
- **2026-11-30** Revisión independiente de la parte 4, en dos vueltas: la primera encontró tres impedimentos (un doble toque podía registrar sin ver el nombre; otra persona podía registrar a la anterior tras "Sin conexión"; bucle de recargas a las 6 h), todos corregidos y verificados. Reglas resultantes: cada pantalla ignora toques durante 800 ms; tras dos "Comprobar" fallidos aparece "Salir sin confirmar", que no niega el registro. Limitación aceptada: si Android cierra la aplicación antes de confirmar una checada y pasan más de 5 min, al escribir el nombre se ofrece el botón siguiente sin indicar si la anterior quedó.
- **2026-11-30** Verificación final de la parte 4: sin impedimentos. Última corrida: pytest 438/438 y navegador 237 comprobaciones, 0 fallos. Observaciones aceptadas, de severidad baja: un atraso del reloj del celular de 2 s o más puede cerrar una pantalla antes de tiempo; la activación se rehabilita a los 20 s aunque el envío siga en curso. El usuario autorizó el commit y las partes 5 a 7.
- **2026-11-30** Implementadas las partes 5 (manifiesto, ícono provisional, service worker que solo guarda la página "Sin conexión"), 6 (CSP estricta, Permissions-Policy y pruebas) y 7 (README y especificación). Sin commit, en revisión independiente.
- **2026-11-30** Revisión independiente de las partes 5 a 7, en dos vueltas. Impedimento corregido y verificado: con la VPN caída la página "Sin conexión" quedaba en blanco. Se agregó la página "El sistema no está disponible". Aceptado: en el peor caso (servidor colgado y después lento) volver puede tardar cerca de 50 s. Fase 2 completa en desarrollo; sin probar en un celular real.
- **2026-12-09** Celulares en el panel (D-127 a D-129): generar código, suspender y reactivar con motivo, revocar; el admin de Django ya no muestra celulares ni códigos.
