# Código seguro: detalle

Requisitos generales y su aplicación en Django (stack propuesto; si el stack cambia, aplica el mismo requisito con la herramienta equivalente). Si algo no está claro, consulta OWASP ASVS o el Cheat Sheet correspondiente antes de inventar una regla.

## Contenido

1. Autenticación
2. Autorización
3. Validación de entrada
4. Prevención de inyección
5. Secretos y datos sensibles
6. Seguridad web
7. Seguridad de base de datos
8. Logs y monitoreo
9. Verificación antes de desplegar

---

## 1. Autenticación

| Requisito | En Django |
|---|---|
| Nunca contraseñas en texto plano; hash reconocido | `PASSWORD_HASHERS` con `Argon2PasswordHasher` primero (requiere `argon2-cffi`, vía `django[argon2]`) |
| Nunca criptografía propia | Usa `django.contrib.auth`, `secrets`, `hashlib`/`hmac`; nunca un esquema inventado |
| Sesiones seguras | Sesiones del servidor de Django; `SESSION_COOKIE_AGE` corto para administradores; `request.session.cycle_key()` / `login()` rota la sesión al iniciar |
| Cookies | `SESSION_COOKIE_SECURE = True`, `SESSION_COOKIE_HTTPONLY = True`, `SESSION_COOKIE_SAMESITE = "Lax"` (o `"Strict"`), `CSRF_COOKIE_SECURE = True` |
| Expiración y logout seguro | Logout por POST con `logout()` (destruye la sesión en el servidor), expiración por inactividad |
| Recuperación de contraseña | Tokens de un solo uso con caducidad (`PasswordResetTokenGenerator`), respuesta idéntica exista o no la cuenta |
| Rate limiting en autenticación | En el proxy (Traefik de Coolify tiene middleware `rateLimit`) y/o en la app (p. ej. `django-axes` para bloqueo por intentos); justificar la dependencia |
| Segundo factor para administradores | TOTP (p. ej. `django-otp`); justificar la dependencia |

## 2. Autorización

- Siempre en el servidor; el frontend solo oculta botones, no protege nada.
- **Denegar por defecto:** cada vista exige autenticación y permiso explícitos (mixins / decoradores en todas, o middleware que exija login salvo una allowlist corta de rutas públicas).
- Mínimo privilegio: cada rol y cada cuenta técnica con lo justo.
- Verifica permiso para **cada** recurso y operación, no solo al entrar a una sección.
- **IDOR / BOLA:** al pedir un objeto por id, consúltalo **filtrado por lo que el usuario puede ver** (`get_object_or_404(Modelo.objects.visibles_para(user), pk=pk)`), nunca `Modelo.objects.get(pk=pk)` y luego "confiar".
- Nunca tomes `rol`, `dueño`, `es_admin`, `puesto_id` ni permisos del cuerpo de la petición para decidir acceso; se derivan de la sesión o del dispositivo autenticado.
- Centraliza las reglas de permisos en un solo módulo para que agregar alcances (p. ej. supervisores por zona en el futuro) sea un cambio en un lugar.

## 3. Validación de entrada

- Valida en el servidor todo: cuerpo, query params, parámetros de ruta, archivos subidos y datos de APIs externas.
- Tipo, formato, longitud, rango y reglas de negocio (Django Forms / serializers con validadores; `max_length` en todo texto).
- Allowlists para opciones fijas (`choices`, `TextChoices`).
- Rechaza de forma segura: mensaje genérico al usuario, detalle solo en el log.
- La validación no sustituye ni a la autorización ni al escape de salida.

## 4. Prevención de inyección

- **SQL:** usa el ORM. Si hace falta SQL crudo: `cursor.execute(sql, params)` con parámetros, nunca f-strings ni `%` con entrada. `extra()` y `RawSQL` solo con parámetros.
- Identificadores dinámicos (columna de orden, dirección): allowlist explícita, p. ej. `{"nombre": "nombre", "-nombre": "-nombre"}`.
- **XSS:** autoescape de plantillas activo; nunca `|safe`, `mark_safe` ni `format_html` con datos de usuario sin escapar; en JS, `textContent` en vez de `innerHTML`; CSP (nativa en Django 6.0+, o `django-csp` en versiones anteriores).
- **Comandos del sistema:** nunca con entrada del usuario; si son inevitables, `subprocess.run([...], shell=False)` con argumentos fijos.
- **Deserialización:** nunca `pickle`, `yaml.load` (sin `SafeLoader`) ni `eval` sobre datos no confiables; JSON con esquema validado.
- **Excel / CSV:** escapa celdas que empiecen con `=`, `+`, `-`, `@` (inyección de fórmulas) en los reportes exportados.

## 5. Secretos y datos sensibles

- Nunca credenciales, llaves, tokens ni llaves privadas en el código.
- Variables de entorno (Coolify las gestiona por servicio) o un gestor de secretos.
- `.env` en `.gitignore` desde el primer commit; solo `.env.example` con valores ficticios.
- Nada de secretos del servidor en el frontend (plantillas, JS, PWA, service worker).
- Nunca en logs: contraseñas, tokens de sesión o de dispositivo, cookies, llaves privadas, contraseñas mensuales de reportes.
- HTTPS en producción, aun dentro de la VPN (la PWA lo exige para el service worker).
- Mínimo privilegio en cuentas de base de datos y servicios.

## 6. Seguridad web

| Requisito | En Django |
|---|---|
| CSRF | `CsrfViewMiddleware` activo; `{% csrf_token %}` en formularios; `CSRF_TRUSTED_ORIGINS` explícito |
| CORS | Si no hay otro origen, no habilitar CORS. Si se necesita, orígenes explícitos (nunca `*` con credenciales) |
| Cabeceras | `SECURE_HSTS_SECONDS`, `SECURE_CONTENT_TYPE_NOSNIFF`, `X_FRAME_OPTIONS = "DENY"`, `SECURE_REFERRER_POLICY`, CSP |
| Rate limiting | Endpoints sensibles: login, búsqueda de nombre en el celular, activación de dispositivo, exportación |
| Límites de tamaño | `DATA_UPLOAD_MAX_MEMORY_SIZE`, `FILE_UPLOAD_MAX_MEMORY_SIZE`, límite en el proxy; paginación en listados |
| Archivos subidos | Si existen: validar tipo real y tamaño, nombre generado por el servidor, fuera del webroot, nunca ejecutables |
| Errores | `DEBUG = False` en producción; páginas 404/500 propias sin trazas |
| Administración | `/admin/` de Django con ruta no obvia, solo por VPN, con 2FA |
| Hosts | `ALLOWED_HOSTS` explícito |

## 7. Seguridad de base de datos

- La app usa una cuenta de PostgreSQL con mínimo privilegio; **nunca** el superusuario `postgres` en tiempo de ejecución. Las migraciones pueden usar una cuenta separada con más permisos.
- Restricciones en la base: `NOT NULL`, `CHECK`, `UNIQUE`, llaves foráneas con `on_delete` pensado (en datos de asistencia, `PROTECT`, nunca `CASCADE`).
- `transaction.atomic()` en operaciones que deben ser consistentes (registrar checada + calcular estado; corrección + auditoría; generar reporte + bitácora).
- Errores de base de datos: se capturan, se registran y se responde un mensaje genérico.
- No expongas campos sensibles: serializa con lista explícita de campos, nunca `fields = "__all__"`.
- Todo cambio de esquema con migraciones; revisa cada migración por pérdida de datos, bloqueos largos y compatibilidad con datos existentes antes de aplicarla.

## 8. Logs y monitoreo

- Logs estructurados (JSON) con nivel, evento, actor (id, no nombre), dispositivo, IP de la VPN y resultado.
- Eventos de seguridad a registrar: login correcto y fallido de administradores, 2FA, activación y revocación de celulares, búsquedas de nombre fallidas, correcciones de registros, validación y exportación de reportes, generación de contraseña mensual (el evento, nunca el valor), cambios de configuración, accesos denegados.
- Sin datos sensibles ni personales innecesarios (ver §5).
- Contra inyección en logs: no interpoles entrada cruda en el mensaje; pásala como campo estructurado y elimina saltos de línea.
- Logs nunca públicos; solo accesibles por VPN.
- Al cliente nunca le llegan detalles internos de excepciones.
- Que el log sirva para investigar: id de petición correlacionable de extremo a extremo.

## 9. Verificación antes de desplegar

- `python manage.py check --deploy` sin advertencias (o cada advertencia justificada).
- Pruebas, linter (p. ej. `ruff`) y tipos (p. ej. `mypy` con `django-stubs`) en verde.
- Auditoría de dependencias (p. ej. `pip-audit`).
- Revisión de que ningún puerto, aparte de WireGuard, quede expuesto en el VPS.
