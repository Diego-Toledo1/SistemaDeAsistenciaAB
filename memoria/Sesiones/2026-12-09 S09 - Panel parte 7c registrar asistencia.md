---
tipo: sesion
numero: 9
fecha: "2026-12-09"
donde: Claude Code (terminal)
---

# S09: Panel, parte 7c (Registrar asistencia, marcar y quitar falta)

Las sesiones de trabajo del 2026-12-07 (partes 6, 7a, 7b1 y 7b2) no dejaron nota propia; lo que se hizo quedó en [[Decisiones]] (D-101 a D-120) y en [[Estado actual]].

## Qué se hizo

- El usuario autoriza ("continua") subir la 7b2 y empezar la 7c: `21c1a15` en GitHub.
- Plan de la 7c presentado y aprobado con tres respuestas (D-121): ampliar Asistencia; la falta marcada "sale con falta y ya"; deshacer con motivo.
- Construido:
  - Dominio: ajuste de falta (marcada o quitada) sobre el día calculado y acciones posibles por día.
  - Datos: tres tipos nuevos en el historial de la persona, con migración `personal.0004`.
  - Servicio con candado, comparación con lo que vio el administrador y doble envío.
  - Pantalla de confirmación con motivo.
  - En Asistencia: columna "Qué dice el sistema", filtro "Sin registrar" y botones por persona (también en el historial de la persona).
  - "Cambios recientes", calendario e Inicio (falta marcada hoy).
- Pruebas: 17 de dominio y 61 de integración nuevas (55 antes de la revisión), con batería de anomalías, más un recorrido en el navegador. Se corrigió un punto doble ("p.m..") que encontró una prueba.
- Verificación antes de la revisión:
  - pytest 1345/1345.
  - Navegador: celular 352 y panel 530.
  - ruff sin errores.
  - mypy con los 26 errores previos.
- Especificación v0.14.
- Revisión independiente: 0 altas, 1 media y 4 bajas, todas corregidas (D-123). Después de corregir:
  - pytest 1351/1351.
  - Navegador: celular 352 y panel 530.
  - ruff sin errores.
  - mypy con los 26 errores previos.
- Commit local de la 7c.

## Decisiones

- D-121 plan de la 7c aprobado por el usuario; D-122 criterios de Claude dentro del plan; D-123 correcciones de la revisión.

## Peticiones tocadas

- [[P-019 Quitar falta y falta manual]] (en desarrollo)

## Dónde se quedó

- 7c terminada, revisada y en commit local, sin subir.

## Qué faltó

- Subir la 7c (autorización).
- El reporte exportado con las faltas ajustadas va en la parte 9.
- Aplicar las migraciones pendientes en la base de desarrollo antes de verla en vivo (ahora también `personal.0004`).

## Próxima sesión

1. Subir la 7c cuando el usuario lo autorice.
2. Siguiente parte del orden D-116: Horarios.
