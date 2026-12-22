# DevSecOps: cómo se trabaja, se revisa y se opera

Fecha de corte: **2026-12-21**. Para el equipo que recibe el proyecto. Completa a `docs/TRASPASO.md` (qué es y en qué estado está) y `docs/DESPLIEGUE.md` (cómo se monta el servidor).

La idea: **ningún cambio llega al servidor sin pasar por las mismas revisiones automáticas**, los secretos nunca entran a git y cada operación del servidor está escrita y probada.

---

## 1. El ciclo, y qué existe en cada paso

| Paso | Qué se hace | Estado |
|---|---|---|
| Planear | Cada requisito es una petición (`memoria/Peticiones/`), cada acuerdo una decisión (`memoria/Decisiones.md`). Lo abierto, en `memoria/Pendientes.md`. | Hecho |
| Programar | Rama por cambio, pruebas con el cambio, guía de la operación antes de programarla (`docs/Guia del sistema.md`). Reglas en `CONTRIBUTING.md`. | Hecho |
| Revisar | Integración continua en cada push y pull request (sección 2). Revisión de otra persona antes de unir a `main`. | Hecho (falta proteger `main`, sección 3) |
| Construir | Imagen `prod` del `Dockerfile`, sin dependencias de desarrollo y con usuario sin privilegios. | Parcial: falta servidor WSGI y estáticos (`DESPLIEGUE.md`, sección 3) |
| Desplegar | Según la alternativa elegida (`DESPLIEGUE.md`, 1.1). Migraciones con el rol dueño; la app con el rol de mínimo privilegio. | No existe |
| Operar | Comandos de cuentas y recuperación (`README.md`), tarea diaria `limpiar_seguridad`, respaldos. | Parcial: comandos hechos; tareas y respaldos sin montar |
| Vigilar | Bitácora del panel (quién hizo qué). Registros del servidor, alertas y monitoreo de disponibilidad. | Solo la bitácora |

## 2. Integración continua

Archivo: `.github/workflows/ci.yml`. Corre en GitHub en cada push a `main`, en cada pull request y a mano (pestaña Actions, "Run workflow"). No usa secretos del repositorio ni despliega nada.

| Revisión | Qué detiene | Cómo correrla en tu máquina |
|---|---|---|
| Estilo y tipos | Código con errores de estilo, imports sin usar, tipos incorrectos | `uv run ruff check src tests manage.py`, `uv run ruff format --check src tests manage.py`, `uv run mypy src tests` |
| Pruebas | Cualquier regla rota: 1850 pruebas de dominio e integración con PostgreSQL 17 real (triggers de solo inserción incluidos) | `docker compose run --rm manage -m pytest` |
| Vulnerabilidades conocidas | Una dependencia con una vulnerabilidad publicada | `uv run pip-audit` |
| Secretos | Una contraseña, llave o token en cualquier commit del historial | `gitleaks git --redact .` (requiere instalar gitleaks) |
| Imagen de producción | Un `Dockerfile` que ya no construye | `docker build --target prod .` |

Las pruebas de navegador (Playwright, `tests/navegador/correr.sh`) **no** están en la integración continua: necesitan Chromium y tardan varios minutos. Córrelas en local antes de unir cualquier cambio de pantallas.

Las acciones de GitHub están fijadas por su hash, no por etiqueta, para que nadie pueda cambiar lo que corre. Dependabot propone cada semana las actualizaciones menores y de corrección; **las versiones mayores no las propone** (`.github/dependabot.yml`): un cambio mayor, como Django 5 a 6, se planea y se prueba aparte. Una vulnerabilidad la sigue detectando `pip-audit` aunque su arreglo sea una versión mayor.

**Si una revisión falla:** se corrige la causa. No se desactiva la revisión, no se borra la prueba y no se ignora una vulnerabilidad sin escribir por qué en `memoria/Decisiones.md`.

## 3. Reglas del repositorio (configurar en GitHub)

Esto se configura en Settings del repositorio y **no está hecho** (lo hace la persona dueña del repositorio):

- [ ] Proteger `main`: cambios solo por pull request, con las cinco revisiones en verde y la aprobación de otra persona. **No disponible en el plan actual** (2026-12-21: GitHub responde "Upgrade to GitHub Pro or make this repository public"). Se activa con GitHub Pro o al transferir el repositorio a una organización de pago de la empresa. **No** hacerlo público.
- [x] Dependabot alerts y Dependabot security updates (activados el 2026-12-21; 0 alertas abiertas).
- [x] Acciones de GitHub limitadas a las de GitHub y `astral-sh/setup-uv`, y obligadas a ir fijadas por hash (2026-12-21).
- [x] Borrar la rama al unir un pull request (2026-12-21).
- [ ] Secret scanning y push protection de GitHub: no disponibles en el plan actual. Mientras tanto, gitleaks en la integración continua revisa todo el historial.
- [ ] Transferir el repositorio a una cuenta u organización de la empresa, o dar acceso al equipo nuevo. Hoy está en la cuenta personal de quien lo empezó.
- [ ] Revisar quién tiene acceso al repositorio cada trimestre.

## 4. Secretos

| Secreto | Dónde vive | Quién lo tiene |
|---|---|---|
| `DJANGO_SECRET_KEY`, contraseñas de la base | Variables del servidor (Coolify, o un `.env` con permisos 600 en el VPS) | Quien opera el servidor |
| `REPORTES_LLAVE` | Igual, **y una copia aparte de los respaldos** (sin ella no se leen las contraseñas mensuales guardadas) | Quien opera el servidor y la dirección |
| `SEGUNDO_FACTOR_LLAVE` | Igual | Quien opera el servidor |
| Llaves de WireGuard | En cada dispositivo y en wg-easy | Quien opera la VPN |
| Credenciales de Vultr, Coolify, DNS | Gestor de contraseñas de la empresa, con segundo factor | Dirección y quien opera |

Reglas:

- Nunca en git, en `memoria/`, en documentos, en chats ni en correos. El `.env` está en `.gitignore`; solo `.env.example` (sin valores) se sube.
- Cada llave se genera en el servidor (`.env.example` explica cómo).
- **Si un secreto se filtra:** cámbialo de inmediato (no basta con borrarlo de git: el historial lo conserva), revisa la bitácora y los registros por uso indebido y anota el incidente. Para `REPORTES_LLAVE` sigue ESPECIFICACION.md 7.3.

## 5. Controles de seguridad del sistema (resumen)

Detalle en `README.md`, `ESPECIFICACION.md` (secciones 7.2 y 10) y `.claude/skills/buenas-practicas/references/controles-ab.md`.

- **Red:** solo por VPN. Docker se salta UFW: publica puertos solo en la IP de la VPN (`DESPLIEGUE.md`, 1.1).
- **Integridad:** checadas, correcciones, reglas, historiales y bitácora son de solo inserción (Django, trigger de PostgreSQL y permisos del rol).
- **Acceso:** Argon2, segundo factor TOTP cifrado, códigos de respaldo, límites de intentos, sesión de 8 horas.
- **Navegador:** CSP estricta sin recursos externos, cookies `Secure` + `HttpOnly` + `SameSite=Strict`, HSTS.
- **Reportes:** cifrados con AES-256 en memoria; nunca se escribe el archivo sin cifrar.
- **Riesgos que quedan:** no se ha hecho una revisión de seguridad contra un servidor de prueba; el cifrado de Excel usa una librería marcada como experimental (`msoffcrypto-tool`); no hay monitoreo ni alertas.

## 5.1 Evaluación del 2026-12-21

Revisión de escritorio y de configuración, **no** una prueba de penetración contra un servidor.

| Revisión | Resultado |
|---|---|
| `manage.py check --deploy` con la configuración de producción | 1 aviso: `SECURE_HSTS_PRELOAD`. Aceptado: la precarga es para dominios públicos; este es interno, detrás de la VPN. |
| Configuración (`config/settings/base.py`) | `DEBUG` apagado por omisión, HTTPS obligatorio, HSTS de un año, cookies `Secure` + `HttpOnly` + `SameSite=Strict`, sesión de 8 h, `X-Frame-Options: DENY`, `nosniff`. |
| SQL crudo | Solo `pg_advisory_xact_lock(%s)` con parámetros (5 lugares) y triggers en migraciones. Sin concatenación. |
| Salida sin escapar (`|safe`, `mark_safe`, `autoescape off`) | Ninguna. |
| `eval`, `exec`, `pickle`, `subprocess`, `os.system` | Ninguno. |
| `csrf_exempt` | Uno: importar Excel. Revisa CSRF dentro (`csrf_protect`) después de poner el manejador de subida, patrón documentado de Django; con pruebas que fuerzan CSRF. |
| Acceso al panel | Todas las vistas llevan `@solo_administradores`; pruebas de acceso anónimo, sin segundo factor y entre administradores. |
| Dependencias | `pip-audit` limpio salvo una excepción revisada (CVE-2026-137940 de Pillow, no alcanzable; D-166). Django actualizado a 5.2.20. |
| Secretos en el historial | `gitleaks` limpio (un falso positivo excluido con su motivo). |
| Imagen de producción | Usuario sin privilegios, sin dependencias de desarrollo. Falta el servidor WSGI. |
| GitHub | Ver sección 3. `main` sin proteger por el plan. |

**Pendiente para dar el sistema por revisado:** prueba de penetración contra un VPS de prueba (skills de `.claude/skills/`), escaneo de puertos desde fuera de la VPN, cabeceras reales detrás del proxy, y revisar el registro de consultas del proxy (D-092) y de PostgreSQL (D-103).

## 6. Mantenimiento

| Cada | Qué |
|---|---|
| Semana | Revisar y unir los pull requests de Dependabot (con la integración continua en verde). |
| Mes | Actualizar Ubuntu, Docker, wg-easy (y Coolify, si se usa). Revisar que el respaldo nocturno existe y pesa lo normal. |
| Trimestre | **Restaurar un respaldo** en un servidor de prueba. Revisar dispositivos de la VPN, celulares en Panel > Celulares, administradores y acceso al repositorio. |
| Año | Revisión de seguridad completa. Revisar el plazo de conservación (LFT arts. 804 y 805). |

## 7. Responsabilidades

| Quién | Qué |
|---|---|
| Dirección de la empresa | Aprueba reglas de negocio y la alternativa de despliegue. Contrata el VPS y el dominio. Guarda copia de `REPORTES_LLAVE`. |
| Responsable técnico (equipo nuevo) | Código, integración continua, despliegue, respaldos, actualizaciones, incidentes. |
| Administradores del panel (4) | Operación diaria: correcciones, celulares, reportes. Avisan de cualquier cosa rara. |

## 8. Lo que falta para cerrar el ciclo

1. Piezas de producción (`DESPLIEGUE.md`, sección 3) y elegir la alternativa (1.1).
2. Proteger `main` y transferir el repositorio (sección 3).
3. Registros del servidor sin datos personales, alerta si el sistema deja de responder y alerta si falla el respaldo.
4. Revisión de seguridad contra un VPS de prueba, con las skills de `.claude/skills/`.
5. Pruebas de navegador en la integración continua, si el equipo lo quiere.
