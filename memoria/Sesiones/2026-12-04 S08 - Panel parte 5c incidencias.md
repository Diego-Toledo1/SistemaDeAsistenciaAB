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
- Revisión independiente: 0 altas, 1 media, 4 bajas, corregidas (D-100). Agregado "Incidencias por revisar" en el Inicio, del diseño aprobado. 11 pruebas más (incluida concurrencia real). pytest 924/924, navegador 267 + panel 289 (una de cuatro corridas se cortó por una espera; las otras pasaron), ruff y mypy sin errores. Commit local `f0fe1de`.
- El usuario autoriza la subida y pide cerrar la sesión: `f0fe1de` en GitHub. Parte 5 completa.

## Decisiones

- D-099 criterios de la parte 5c; D-100 correcciones de su revisión.

## Peticiones tocadas

- [[P-018 Propuesta de paneles RH y supervisor]]

## Dónde se quedó

- Parte 5 completa y en GitHub (5c: `f0fe1de`). Sesión cerrada a petición del usuario.

## Qué faltó

- Respuestas del jefe pendientes (D-096, D-098, D-100).
- Aplicar `registros.0004` y `0005` en la base de desarrollo antes de verla en vivo.
- Vigilar el corte intermitente de la prueba de navegador.

## Próxima sesión

1. Parte 6 del panel: botón de duda, título por empresa y Mensajes (plan y autorización). → [[P-018 Propuesta de paneles RH y supervisor]]
