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
- A petición del usuario, para ver el panel en vivo: migraciones aplicadas a la base de desarrollo (faltaban `catalogos.0002` y `personal.0002`), datos inventados con `sembrar_prueba` (64 empleados, 6355 checadas; irreversibles salvo recreando la base de desarrollo) y servidor de desarrollo en `http://localhost:8000`. El administrador lo crea el usuario con `crear_administrador` (la contraseña temporal no se anota).
- Commit de la parte 4 autorizado por el usuario ("haz la revisión y después haz el commit"); después el usuario autorizó la subida: `20d290b` en GitHub.

- Primera prueba en vivo del usuario: entró al admin de Django (lo feo); `/panel/` le gusta. Pide documentar en Obsidian todo lo que se hace, corrige y cambia.
- Parte 5 aprobada (D-094). Parte 5a escrita:
  - Servicio `registros/correcciones.py` (ajustar y anular, con candado por empleado y bitácora) y reglas puras en `dominio/correcciones.py` (`validar_ajuste`, `validar_anulacion`).
  - `calculo.checadas_vigentes` (lectura extraída de `evaluar_periodo` a `_leer_checadas`, sin cambiar su comportamiento).
  - Pantallas: registrar vacaciones, cancelar vacaciones, corregir checada (con paso de confirmación); avisos de éxito en la plantilla base; botones en el panel del empleado.
  - Corrección propia: el motivo se validaba contando letras; la base exige 3 seguidas ("a b c" habría dado error 500). Ajustado, con prueba.
  - Ajuste de diseño: la confirmación de la corrección va arriba de la tabla (en celular quedaba oculta abajo).
  - Pruebas: 6 de dominio y 39 de integración nuevas; prueba de navegador con el flujo completo y capturas. pytest 732/732, navegador 267 + panel 213, ruff y mypy sin errores. Especificación v0.10.

- Revisión independiente de la 5a: 0 altas, 5 medias, 7 bajas. Corregidas (D-096): doble envío y confirmación desactualizada (huella del día), horario de verano, zona de cada checada, días con varios desórdenes, motivo con caracteres invisibles, candado sobre el puesto, aviso al anular en la jornada en curso. 11 pruebas nuevas. pytest 743/743, navegador 267 + panel 213, ruff y mypy sin errores. Commit local de la 5a (autorizado en el plan D-094); la subida espera autorización.
- Subida de la 5a autorizada por el usuario: `d193055` en GitHub.
- Parte 5b escrita (D-097): registro manual completo (puesto, zona, fuera de puesto, ubicación; migración `registros.0004`), corrección de registros manuales, pantalla con confirmación y datos de la persona, botones en Inicio y en el panel del empleado. Hallazgo propio: la restricción dejaba pasar zona o tipo nulos (`NULL IN (...)`); corregido. Doble envío de vacaciones con aviso claro. pytest 791/791, navegador 267 + panel 251, ruff y mypy sin errores. Especificación v0.11.
- Revisión independiente de la 5b: 1 alta (el celular no contaba los registros manuales), 2 medias, 4 bajas. Corregidas 6, una aceptada (D-098). Petición del usuario: probar anomalías mínimas (doble registro, registro distinto, números en lugar de letras); 46 pruebas nuevas (40 de anomalías) y el motivo y la ubicación exigen letras. Se comprobó que las pruebas del hallazgo alto fallan sin el arreglo. pytest 837/837, navegador 267 + panel 251, ruff y mypy sin errores. Commit y subida autorizados por el usuario.

## Decisiones

- D-090 nota y manejo de la zona horaria; D-091 enlaces del Inicio; D-092 nombre en la URL; D-093 riesgos aceptados de la segunda revisión; D-094 plan de la parte 5; D-095 criterios de la parte 5a; D-096 correcciones de su revisión y preguntas abiertas; D-097 criterios de la parte 5b; D-098 correcciones de su revisión.

## Peticiones tocadas

- [[P-018 Propuesta de paneles RH y supervisor]]
- [[P-006 Exportación cifrada Excel y PDF]] (nota de zona horaria en exportaciones)

## Dónde se quedó

- Parte 4 (`20d290b`) y 5a (`d193055`) en GitHub. 5b revisada, corregida y subida (`02bba77`).

## Qué faltó

- Respuestas: tope de vacaciones y bloqueo de anular en jornada en curso (D-096).

## Próxima sesión

1. Parte 5b: registro manual (incluye corregir registros manuales).
2. Parte 5c: incidencias.
3. Parte 5: registro manual, correcciones, incidencias y vacaciones.
