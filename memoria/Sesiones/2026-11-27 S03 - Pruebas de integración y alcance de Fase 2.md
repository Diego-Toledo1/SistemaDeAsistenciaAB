---
tipo: sesion
numero: 3
fecha: "2026-11-27"
donde: Claude Code (terminal)
---

# S03: Pruebas de integración y alcance de la Fase 2

## Qué se hizo

- Primera corrida de las pruebas de integración en Docker: migraciones OK; falló la prueba del TRUNCATE por un defecto de la prueba (FK diferidas de Django). Se comprobó a mano que el trigger sí bloquea el TRUNCATE y se corrigió la prueba (`SET CONSTRAINTS ALL IMMEDIATE`). Commit `36c6655`.
- pytest en Docker usaba `config.settings.dev`; se agregó `--ds=config.settings.test` en `addopts`. Commit `9555fd7`. 98/98 pruebas.
- Repositorio remoto **privado** creado en GitHub (`Diego-Toledo1/SistemaDeAsistenciaAB`) y `main` subida. Hubo que iniciar sesión de `gh` en una terminal aparte (con `!` dentro de Claude Code el código de dispositivo no funcionó).
- Alcance de la Fase 2 definido y plan detallado aprobado → [[P-015 Fase 2 celular del puesto]].
- Implementada la parte 1 del plan (dominio): `resolver_empleado` (homónimos, D-029) e incidencia `FUERA_DE_PUESTO` (D-028), con pruebas (77/77 del dominio).

## Decisiones

- D-028 Se puede checar en otro puesto; queda incidencia "checó fuera de su puesto".
- D-029 Homónimos: desempate por el puesto del celular; si no, "Pide ayuda al administrador" (provisional).
- D-030 Sin conexión no se registra.
- D-031 Códigos de activación y revocación desde el admin de Django mientras no exista el panel.

## Peticiones tocadas

- [[P-015 Fase 2 celular del puesto]] (nueva), [[P-002 Identificación del empleado]], [[P-001 Registro de entrada, comida y salida]], [[P-014 Fase 1 estructura y modelo de datos]]

## Dónde se quedó

Parte 1 del plan de la Fase 2 (dominio) hecha y probada. Lo demás (celulares, checadas, pantallas, PWA) sin empezar.

## Qué faltó

- Partes 2 a 7 del plan de [[P-015 Fase 2 celular del puesto]].
- Nota técnica: mypy con caché vieja (`.mypy_cache`) dio 5 errores falsos `django-manager-missing`; con caché limpia, sin errores. Si vuelve a pasar, borrar `.mypy_cache/`.

## Próxima sesión

Seguir el plan de P-015 desde la parte 2 (servicios de celulares: código, activación, revocación).
