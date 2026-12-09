---
tipo: sesion
numero: 9
fecha: "2026-12-09"
donde: Claude Code (terminal)
---

# S09: Panel, parte 7c (Registrar asistencia, marcar y quitar falta), Horarios, Celulares, Reglas, Bitácora y Administradores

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
- El usuario autoriza ("sí, súbela y sigue con Celulares"): Horarios en GitHub (`147f56f`).
- Plan de Celulares aprobado con lo recomendado (D-127): suspender y reactivar con motivo, revocar y activar otro en vez de mover de puesto, aviso fijo en el celular suspendido, quitar celulares del admin de Django.
- Construido:
  - Celular suspendido e historial del celular de solo inserción (migración `dispositivos.0002`); servicio de suspender, reactivar y revocar con motivo, candado y doble envío.
  - Celular: aviso fijo de suspendido (comprueba cada 30 s), API con 423 `suspendido`, checadas y dudas rechazadas a media petición.
  - Panel: lista con filtros, generar código (se muestra una vez), pantallas de suspender, reactivar y revocar con historial; enlace desde Catálogos. Se quitó el admin de Django de celulares.
- Error propio corregido durante el desarrollo: había puesto "solo vale el último código del puesto", que rompía activar varios celulares del mismo puesto (lo detectaron pruebas existentes); se quitó (D-128).
- Revisión independiente: 0 altas, 2 medias y 4 bajas; corregidas todas (D-129). Verificación final:
  - pytest 1458/1458.
  - Navegador: celular 352 y panel 706 (la prueba nueva de "Sin conexión" a suspendido se comprobó quitando el arreglo).
  - ruff sin errores.
  - mypy con los 26 errores previos.
- Especificación v0.16. Commit local de Celulares.
- El usuario autoriza ("sí, súbela y sigue con Reglas"): Celulares en GitHub (`57837d3`).
- Plan de Reglas aprobado con lo recomendado (D-130): sección "Reglas" con vigentes, programadas e historial; versión nueva desde hoy o después con confirmación (antes y después) y motivo; festivos como lista de fechas; corregir con otra versión de la misma fecha.
- Revisión independiente: 1 importante y 3 menores, corregidas todas (D-131). Verificación final: pytest 1500/1500, navegador celular 352 y panel 774, ruff limpio, mypy con los 26 previos, sin migraciones pendientes. Prueba de mutación: sin la protección del reloj, la prueba falla.
- Especificación v0.17. Commit local de Reglas.
- El usuario pide "termina los puntos 1, 2 y 3": Reglas en GitHub (`5e388a7`); migraciones aplicadas en la base de desarrollo (quedan 0 pendientes); Bitácora y Administradores.
- Plan aprobado con lo recomendado (D-132). Revisión independiente: 1 importante (códigos sin límite al desactivar) y 5 menores, corregidas todas (D-133). Verificación final: pytest 1536/1536, navegador celular 352 y panel 845, ruff limpio, mypy con los 26 previos, sin migraciones pendientes. Prueba de mutación del límite de intentos: falla sin el arreglo.
- Especificación v0.18. Commit local de Bitácora y Administradores.

## Decisiones

- D-121 plan de la 7c aprobado por el usuario; D-122 criterios de Claude dentro del plan; D-123 correcciones de la revisión.
- D-124 plan de Horarios aprobado por el usuario; D-125 criterios de Claude; D-126 correcciones de la revisión.
- D-127 plan de Celulares aprobado por el usuario (reemplaza D-031); D-128 criterios de Claude; D-129 correcciones de la revisión.
- D-130 plan de Reglas aprobado por el usuario; D-131 criterios de Claude y correcciones de la revisión.
- D-132 plan de Bitácora y Administradores aprobado por el usuario; D-133 criterios y correcciones.

## Peticiones tocadas

- [[P-019 Quitar falta y falta manual]] (en desarrollo)
- [[P-018 Propuesta de paneles RH y supervisor]] (Horarios, Celulares, Reglas, Bitácora y Administradores)
- [[P-016 Alta y contraseña de administradores]] (desactivar en el panel, reactivar por comando)
- [[P-015 Fase 2 celular del puesto]] (códigos desde el panel)

## Dónde se quedó

- 7c, Horarios, Celulares y Reglas en GitHub. Bitácora y Administradores terminadas, revisadas y en commit local, sin subir. Parte 7 del panel completa.

## Qué faltó

- Subir Bitácora y Administradores (autorización).
- El reporte exportado con las faltas ajustadas va en la parte 9.

## Próxima sesión

1. Subir Bitácora y Administradores cuando el usuario lo autorice.
2. Siguiente: lo que decida el usuario (reportes, parte 9, o el despliegue).
