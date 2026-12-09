---
tipo: sesion
numero: 9
fecha: "2026-12-09"
donde: Claude Code (terminal)
---

# S09: Panel, parte 7c (Registrar asistencia, marcar y quitar falta) y Horarios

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
- El usuario autoriza ("sí, súbela y sigue con Horarios"): 7c en GitHub (`64839ef`).
- Plan de Horarios aprobado con lo recomendado (D-124): crear uno nuevo en vez de cambiar horas de uno usado, fecha desde hasta 60 días adelante, sin cambio masivo por ahora.
- Construido:
  - Horario activo o inactivo; historial de horario de solo inserción con autor; movimiento "Cambio de horario" (migración `personal.0005`).
  - Servicio: crear, cambiar, renombrar, activar o desactivar, y asignar a una persona con fecha desde, candado, doble envío y bitácora sin motivo.
  - Pantallas: Horarios (lista, gráfica, aviso de quién no tiene horario), agregar o cambiar, desactivar, y cambiar o asignar el horario de una persona con su historial.
  - Botones "Asignar horario" en Asistencia y en el historial de la persona; el alta solo ofrece y acepta horarios activos.
- Pruebas: 70 de integración nuevas (con anomalías: dígitos de ancho completo, horas falsificadas, doble envío, fechas raras) y recorrido en el navegador.
- Revisión independiente: 0 altas, 2 medias y 7 bajas; corregidas todas salvo una baja (D-126). Después de corregir:
  - pytest 1423/1423.
  - Navegador: celular 352 y panel 631.
  - ruff sin errores.
  - mypy con los 26 errores previos.
- Especificación v0.15. Commit local de Horarios.

## Decisiones

- D-121 plan de la 7c aprobado por el usuario; D-122 criterios de Claude dentro del plan; D-123 correcciones de la revisión.
- D-124 plan de Horarios aprobado por el usuario; D-125 criterios de Claude; D-126 correcciones de la revisión.

## Peticiones tocadas

- [[P-019 Quitar falta y falta manual]] (en desarrollo)
- [[P-018 Propuesta de paneles RH y supervisor]] (Horarios)

## Dónde se quedó

- 7c en GitHub. Horarios terminada, revisada y en commit local, sin subir.

## Qué faltó

- Subir Horarios (autorización).
- El reporte exportado con las faltas ajustadas va en la parte 9.
- Aplicar las migraciones pendientes en la base de desarrollo antes de verla en vivo (ahora también `personal.0004` y `0005`).

## Próxima sesión

1. Subir Horarios cuando el usuario lo autorice.
2. Siguiente parte del orden D-116: Celulares.
