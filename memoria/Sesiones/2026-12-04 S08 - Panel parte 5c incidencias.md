---
tipo: sesion
numero: 8
fecha: "2026-12-04"
donde: Claude Code (terminal)
---

# S08: Panel, parte 5c (incidencias)

Continuación de la conversación de [[2026-12-03 S07 - Revision panel parte 4]].

## Qué se hizo

- El usuario autoriza la 5c ("sí, sigue con la 5c").
- Pantalla Incidencias según el diseño aprobado: periodo (por omisión 7 días, tope 31), filtros por nombre, incidencia, revisión, tipo y lugar; cuenta de pendientes y revisadas; "Marcar revisada" con comentario en pantalla propia que regresa a la lista con los mismos filtros; enlace a corregir las checadas del día.
- Tabla nueva `RevisionIncidencia` de solo inserción (trigger y permisos), una por persona, día e incidencia; bitácora sin comentario (migración `registros.0005`).
- Enlaces del Inicio "Servicios con más faltas" e incidencias de la semana hacia Incidencias.
- Estilo: los botones de filtro ocupan su propio renglón en celular; subtítulos en bloque dentro de datos (afectaba también la confirmación del registro manual).
- Pruebas: 76 nuevas, con batería de anomalías pedida por el usuario. pytest 913/913, navegador 267 + panel 289, ruff y mypy sin errores. Especificación v0.12.
- Revisión independiente: 0 altas, 1 media, 4 bajas, corregidas (D-100). Agregado "Incidencias por revisar" en el Inicio, del diseño aprobado. 11 pruebas más (incluida concurrencia real). pytest 924/924, navegador 267 + panel 289 (una de cuatro corridas se cortó por una espera; las otras pasaron), ruff y mypy sin errores. Commit local.

## Decisiones

- D-099 criterios de la parte 5c; D-100 correcciones de su revisión.

## Peticiones tocadas

- [[P-018 Propuesta de paneles RH y supervisor]]

## Dónde se quedó

- 5c revisada, corregida y en commit local; la subida espera autorización.

## Qué faltó

- Respuestas del jefe pendientes (D-096, D-098).

## Próxima sesión

1. Subir la 5c con autorización.
2. Parte 6 del plan del panel. → [[P-018 Propuesta de paneles RH y supervisor]]
