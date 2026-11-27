# Registro de asistencia A&B

Sistema de asistencia para guardias y personal de limpieza. Especificación: `ESPECIFICACION.md`. Memoria del proyecto (Obsidian): `memoria/`.

Estado: **Fase 1** (estructura, modelo de datos y lógica de dominio). No hay pantallas todavía.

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

## Reglas de diseño

- Las reglas de negocio (tolerancia, días laborales, comida, festivos) viven en la tabla `ConfiguracionReglas`, versionada por `vigente_desde`. Nada está fijo en el código.
- Checadas, correcciones, configuración y bitácora son **de solo inserción**: Django lo impide, un trigger de PostgreSQL lo impide y el rol de la app no tiene `UPDATE`/`DELETE`.
- La hora de la checada la pone el servidor. Los cálculos se hacen en la zona horaria del puesto.
- Las pruebas de integración usan transacciones; no uses `transaction=True` en pytest-django: el `TRUNCATE` del reinicio choca con los triggers.
