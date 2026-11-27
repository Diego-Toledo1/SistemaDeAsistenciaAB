---
tipo: sesion
numero: 2
fecha: 2026-11-27
donde: Claude Code (terminal)
---

# S02: Fase 1, estructura y dominio

## Qué se hizo

- Plan de la Fase 1 presentado y aprobado; respuestas del usuario registradas (D-023 a D-027).
- `git init` (rama `main`) y `.gitignore` (`.env` y `.obsidian/` fuera). **Sin commit todavía.**
- Proyecto Django 5.2 LTS + PostgreSQL 17 con Docker Compose, `.env.example`, `uv.lock`, ruff, mypy (strict) y pytest.
- Modelos: Estado, Empresa, Servicio, Puesto (zona horaria con allowlist), Horario, Empleado, AsignacionHorario, Dispositivo, CodigoActivacion, Checada, Correccion, ConfiguracionReglas (versionada) y Bitacora.
- Inmutabilidad en tres capas para checadas, correcciones, configuración y bitácora: Django, trigger de PostgreSQL y rol de app solo con SELECT/INSERT.
- Dominio puro: botón según el estado, retardo, falta, salida faltante, incidencias de comida y normalización del nombre. 69 pruebas en los bordes, todas pasan.
- `ESPECIFICACION.md` pasa a v0.4.

## Decisiones

D-023 a D-027 en [[Decisiones]].

## Peticiones tocadas

[[P-014 Fase 1 estructura y modelo de datos]], [[P-001 Registro de entrada, comida y salida]], [[P-004 Faltas y retardos]]

## Dónde se quedó

Código de la Fase 1 escrito; linter, tipos, `check` y `pip-audit` limpios. **Las pruebas de integración (PostgreSQL) no se han corrido**: Docker está apagado y el usuario no tiene permiso sobre el socket.

## Qué faltó

- Correr `docker compose run --rm manage -m pytest` (integración: triggers, restricciones, permisos del rol de la app).
- Primer commit: hecho (`35ee155`). Docker habilitado; falta reabrir sesión para usarlo.

## Próxima sesión

Encender Docker, correr las pruebas de integración y hacer el primer commit. Después: definir la Fase 2.
