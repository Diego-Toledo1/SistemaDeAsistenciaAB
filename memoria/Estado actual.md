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
- Pruebas de integración en Docker (2026-11-27): migraciones OK y **98 de 98 pasan**. Se corrigió la prueba del TRUNCATE (`SET CONSTRAINTS ALL IMMEDIATE` antes del SQL: las FK diferidas de Django hacían que PostgreSQL rechazara el TRUNCATE antes de llegar al trigger). Commit `36c6655`.
- pytest ya usa `config.settings.test` también en Docker (`--ds` en `addopts` de `pyproject.toml`, 2026-11-27): 98/98 en Docker y 69/69 de dominio en local.
- Primer commit `35ee155` en `main` (2026-11-27).
- Especificación en v0.4 (D-023 a D-027). Nada aprobado por el jefe.

## Próximo paso

1. Definir el alcance de la Fase 2.
   (servicio de registro de checadas, activación de celulares, PWA).

## Esperando respuesta del usuario

- Ver el resto en [[Pendientes]].
