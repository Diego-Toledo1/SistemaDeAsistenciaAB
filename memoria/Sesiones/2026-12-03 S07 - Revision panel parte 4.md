---
tipo: sesion
numero: 7
fecha: "2026-12-03"
donde: Claude Code (terminal)
---

# S07: Revisión del panel, parte 4

## Qué se hizo

- Lectura de la memoria y resumen al usuario.
- Revisión independiente de la parte 4 del panel (Inicio, Empleados, panel del empleado y Asistencia), autorizada por el usuario. Resultado: 0 altas, 1 media, 5 bajas.
  - M1: cerca de la medianoche de CDMX, el día ya cerrado de zonas adelantadas (Cancún) no se puede consultar y la fecha explícita igual a "hoy" se trata como "hoy de cada puesto"; en zonas atrasadas (Tijuana) el historial del Inicio cuenta un día en curso.
  - B1: el historial del mes del empleado dibuja todos los días con el horario vigente al final del mes (solo lo dibujado, no el cálculo).
  - B2: el calendario del empleado oculta anomalías en días NO_APLICA o de descanso con checadas; "Sin calcular" usa el rojo de la falta.
  - B3: la especificación dice que cada número del Inicio enlaza a Asistencia; "Retardos de hoy", el porcentaje y "Servicios con más faltas" no enlazan.
  - B4: POST anónimo a pantallas del panel responde 405 en vez de 404 (orden de decoradores).
  - B5: el nombre buscado viaja en la URL (registros del proxy).
  - Aclaración del revisor: no existe restricción de administradores por empresa; D-079 dice que los 4 ven las tres empresas.

- Corrección de los hallazgos, cada uno con prueba de regresión que fallaba antes (15 casos nuevos):
  - M1: fecha elegida se respeta; tope = día más adelantado entre las zonas permitidas; historial del Inicio hasta el último día cerrado en el puesto de todos. Nota de zona horaria en Inicio, Asistencia y panel del empleado (pedida por el usuario).
  - B1: horario vigente de cada día (`horarios_por_fecha`, una consulta).
  - B2: incidencias antes de descanso y fuera del periodo; "Sin calcular" en gris.
  - B3: enlaces del porcentaje y de "Retardos de hoy"; especificación precisada.
  - B4: `solo_administradores` antes de `require_GET` (POST anónimo = 404).
  - B5: se deja como pendiente del despliegue.
- Verificaciones: pytest 691/691; ruff check y format sin cambios pendientes; mypy sin errores; navegador 267 + panel 146 sin fallos; capturas revisadas.
- Especificación a v0.9.
- Segunda revisión independiente (de las correcciones, pedida por el usuario): sin altas ni medias, 5 bajas. Atendidas: docstring de `leer_fecha`, título "Vacaciones, checó en vacaciones" en el calendario, prueba que documenta el 403 por CSRF. Aceptadas y documentadas en D-093: 403 por CSRF, empleado dado de baja en otra zona (gráficas conservadoras), comparación de Asistencia con la semana del centro.
- Verificación final: pytest 693/693; ruff y mypy sin errores; navegador 267 + panel 146 sin fallos.
- Commit de la parte 4 autorizado por el usuario ("haz la revisión y después haz el commit"); la subida a GitHub no se pidió.

## Decisiones

- D-090 nota y manejo de la zona horaria; D-091 enlaces del Inicio; D-092 nombre en la URL; D-093 riesgos aceptados de la segunda revisión.

## Peticiones tocadas

- [[P-018 Propuesta de paneles RH y supervisor]]
- [[P-006 Exportación cifrada Excel y PDF]] (nota de zona horaria en exportaciones)

## Dónde se quedó

- Parte 4 revisada dos veces y en commit local; falta subirla a GitHub (requiere autorización).

## Qué faltó

- Subida a GitHub de la parte 4.

## Próxima sesión

1. Con autorización: subir la parte 4.
2. Parte 5: registro manual, correcciones, incidencias y vacaciones.
