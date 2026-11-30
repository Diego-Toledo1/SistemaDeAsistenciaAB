# Registro de asistencia A&B

Sistema de asistencia para guardias y personal de limpieza. Especificación: `ESPECIFICACION.md`. Memoria del proyecto (Obsidian): `memoria/`.

Estado: **Fase 2** en desarrollo. Hay activación de celulares (`/celular/activar/`) y códigos y revocación en el admin de Django (`DJANGO_ADMIN_RUTA`); faltan las checadas y las pantallas del empleado.

## Estructura

```
src/config/                 configuración de Django (base, dev, test)
src/asistencia/dominio/     reglas de negocio en Python puro (sin BD ni HTTP)
src/asistencia/comun/       tablas de solo inserción (Django + trigger + permisos)
src/asistencia/<app>/       modelos: catalogos, personal, dispositivos, registros,
                            configuracion, auditoria
tests/dominio/              pruebas unitarias (no requieren base de datos)
tests/integracion/          pruebas con PostgreSQL (dentro de Docker)
docker/postgres/init/       crea el rol dueño y el rol de la app
```

## Preparar el entorno local

Requisitos: [uv](https://docs.astral.sh/uv/) y Docker con Compose.

```bash
cp .env.example .env          # y cambia todos los "cambia-esto" por valores aleatorios
uv sync                       # dependencias (Python 3.13, lockfile uv.lock)
```

## Comandos

```bash
# Pruebas del dominio (sin base de datos)
uv run pytest tests/dominio

# Linter, formato y tipos
uv run ruff check src tests manage.py
uv run ruff format --check src tests manage.py
uv run mypy src tests manage.py

# Vulnerabilidades conocidas en dependencias
uv run pip-audit

# Base de datos y pruebas completas (rol dueño)
docker compose run --rm manage manage.py migrate
docker compose run --rm manage -m pytest

# Servidor de desarrollo (rol de la app, solo en 127.0.0.1:8000)
docker compose up web
```

## Verificar pantallas en navegador (solo desarrollo)

Playwright no forma parte de la aplicación ni de la imagen de producción.

```bash
npm ci --ignore-scripts
npx playwright install chromium-headless-shell
node .claude/skills/senior-frontend/scripts/check_ui.mjs "http://127.0.0.1:8000/celular/" --out .ui-check
```

Flujo completo del empleado (activar, checar, señal cortada, errores y tamaños de pantalla), contra el servidor de desarrollo y una base temporal con datos inventados que se crea y se borra sola:

```bash
tests/navegador/correr.sh
```

## Reglas de diseño

- Las reglas de negocio (tolerancia, días laborales, comida, festivos) viven en la tabla `ConfiguracionReglas`, versionada por `vigente_desde`. Nada está fijo en el código.
- Checadas, correcciones, configuración y bitácora son **de solo inserción**: Django lo impide, un trigger de PostgreSQL lo impide y el rol de la app no tiene `UPDATE`/`DELETE`.
- La hora de la checada la pone el servidor. Los cálculos se hacen en la zona horaria del puesto.
- Las pruebas de integración usan transacciones; no uses `transaction=True` en pytest-django: el `TRUNCATE` del reinicio choca con los triggers.

## Crear un administrador

En una terminal interactiva del servidor, nunca en una tarea automática ni en un comando de despliegue, porque la salida contiene una contraseña y quedaría en los registros de la plataforma:

```bash
docker compose exec web python manage.py crear_administrador <usuario>
```

Antes, confirmar que `DJANGO_SETTINGS_MODULE` apunta a la configuración de ese entorno (`manage.py` usa la de desarrollo si falta). El comando muestra una sola vez una contraseña temporal (un solo acceso, 24 h). En su primer acceso la persona pone su contraseña, configura la app del segundo factor y guarda sus códigos de respaldo. No usar `createsuperuser`: omite este proceso y da todos los permisos.

## Recuperar el acceso de un administrador

Si perdió la app y los códigos de respaldo, o alguien que conoce su contraseña lo mantiene bloqueado, se atiende desde el servidor, con autorización:

1. Darle una contraseña temporal (`manage.py restablecer_contrasena <usuario>`), que también cierra sus sesiones y conserva su app. No usar `changepassword`: deja inservible una temporal pendiente y no queda en la bitácora.
2. En `manage.py shell`, quitar los bloqueos con `limites.limpiar(ambito, clave)` (`asistencia.seguridad.limites`). La clave es el id de la cuenta en los ámbitos `admin_2fa`, `admin_2fa_dia`, `admin_2fa_alta`, `admin_cambio` y `admin_respaldo`, y el nombre de usuario en minúsculas en `admin_password`.
3. Si perdió la app, borrar su `TOTPDevice` y sus `CodigoRespaldo`: la configurará de nuevo en su siguiente acceso. Debe hacerlo de inmediato, porque mientras tanto la cuenta solo tiene contraseña.

## Incidente: la temporal "ya se usó" y su dueño no la usó

Tratarlo como intrusión; no basta con restablecer, porque la app registrada puede ser del intruso:

1. Desactivar la cuenta y revisar en la bitácora `CONTRASENA_TEMPORAL_USADA` (fecha e IP), `SEGUNDO_FACTOR_CONFIGURADO` y lo que hizo después, sobre todo `CODIGO_ACTIVACION_GENERADO`.
2. Revocar los celulares que se hayan activado con códigos generados por esa cuenta.
3. Borrar su `TOTPDevice` y sus `CodigoRespaldo`, reactivarla, restablecer la contraseña y entregarla en persona.
