---
tipo: estado
actualizado: 2026-11-27
ultima_sesion: "[[2026-11-27 S02 - Fase 1 estructura y dominio]]"
fase: Fase 1 (estructura, modelo de datos y dominio)
---

# Estado actual

## Dónde nos quedamos

- Fase 1 escrita: proyecto Django + PostgreSQL con Docker Compose, modelos y lógica de dominio pura. Ver `README.md`. → [[P-014 Fase 1 estructura y modelo de datos]]
- Pruebas del dominio: 69 pasan. Ruff, mypy strict, `manage.py check` y `pip-audit` limpios.
- **Pruebas de integración sin correr**: Docker ya está activo y el usuario ya está en el grupo `docker`, pero falta reabrir la sesión para que el grupo aplique.
- Primer commit `35ee155` en `main` (2026-11-27).
- Especificación en v0.4 (D-023 a D-027). Nada aprobado por el jefe.

## Próximo paso

1. Encender Docker y correr `docker compose run --rm manage manage.py migrate` y `docker compose run --rm manage -m pytest`.
2. Definir el alcance de la Fase 2 (servicio de registro de checadas, activación de celulares, PWA).

## Esperando respuesta del usuario

- Reabrir sesión / Claude Code para que el grupo `docker` aplique.
- Ver el resto en [[Pendientes]].
