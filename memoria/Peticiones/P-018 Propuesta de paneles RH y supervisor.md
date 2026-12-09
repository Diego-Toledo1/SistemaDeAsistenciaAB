---
tipo: peticion
id: P-018
estado: en-desarrollo
creada: 2026-12-01
actualizada: 2026-12-09
aprobado_jefe: false
---

# P-018: Propuesta de paneles de RH y supervisor

Origen: archivo `dashboard.txt` del usuario, fuera del repositorio. Complementa [[P-005 Dashboard del administrador]]. Nada de esto está decidido hasta que el usuario responda las preguntas.

## Versión vigente (2026-12-01, D-061 a D-082)

- Tres empresas: A&B, Shalom y Zabdi (D-075). La empresa es de la persona; un lugar puede tener dos (D-078). Un reporte por empresa (D-079).
- Vacaciones en Empleados, obligatorias para que no cuenten como falta (D-072).
- Sin supervisores. Dos paneles: tablero general y panel del empleado.
- Zona, ciudad, servicio y puesto. Solo entradas, salidas y comida, además de vacaciones.
- Botón de duda o asistencia en el celular; los mensajes llegan al panel.
- Datos, registro manual, reportes y apariencia: D-066 a D-069.
- Turnos y días de descanso: pendientes.

## Propuesta original del usuario

- **Administración y RH:** indicadores generales, empleados, asistencias, incidencias, horarios y turnos, reportes y estadísticas.
- **Supervisor:** personal a su cargo, asistencia del equipo, incidencias, reportes de equipo y "Atención inmediata".
- **Orden:** estructura de RH, empleados, asistencias, incidencias, supervisor, reportes.
- **Conceptos separados:** asistencia, incidencia, solicitud, autorización.
- **Apariencia:** bordes suaves, colores adecuados para un panel administrativo, animaciones suaves, pulso al pasar el cursor por botones y gráficas, leve separación entre las piezas de cada gráfica.

## Contraste con el sistema actual

| Elemento | Situación |
|---|---|
| Presentes, retardos, faltas, salida faltante, comida, fuera de puesto | `evaluar_dia` ya calcula las incidencias de un día; falta consultarlo para muchos empleados, admitir varias zonas horarias (D-046) y aplicar correcciones |
| Listado, búsqueda por nombre, puesto, fecha de ingreso, horario, historial | Los datos existen; faltan las pantallas |
| Catálogo de horarios y asignaciones | Los datos existen; un horario por empleado con vigencia |
| Registro manual y correcciones | Existe el modelo `Correccion`; ningún proceso lo usa todavía |
| Departamento, sucursal, supervisor, número de empleado | No existen |
| Estatus suspendido; faltas justificadas, permisos, incapacidades, vacaciones | No existen; permisos y vacaciones siguen pendientes ([[P-004 Faltas y retardos]]) |
| Turnos, cambios de turno | Un solo tipo de turno, de día (D-026) |
| Días de descanso | Globales: domingo. La propuesta sugiere otros por persona |
| Solicitudes y su autorización | El empleado no tiene cuenta; solo el celular compartido del puesto |
| Registros duplicados | La base los impide (una checada por tipo y día); solo podrían venir de correcciones |
| Incidencia pendiente o resuelta | Hoy se calcula cada vez; no se guarda una revisión |

## Anomalías

1. Rol de supervisor: contradice D-058 y la especificación ("por ahora no").
2. Menciona tres tableros y describe dos.
3. No incluye comida, registro manual, correcciones, bitácora, celulares, reglas ni catálogos.
4. Usa departamento y sucursal; el proyecto usa zona, ciudad, servicio y puesto (D-057).
5. Mezcla ausente, sin registro de entrada y falta: la falta solo existe al cerrar el día.
6. El porcentaje de asistencia no tiene fórmula.
7. Solicitudes sin un medio para que el empleado las haga.
8. Un supervisor que registra y también autoriza una incidencia de su equipo se aprueba a sí mismo.
9. Reportes diarios, semanales, anuales y por departamento; lo acordado es mensual, por zona, empresa y estado, con verificación y cifrado. No se exporta sin esos controles.
10. "Información personal" sin límite: el proyecto guarda el mínimo necesario.
11. El pulso no existe en pantallas táctiles y puede molestar si es continuo.
12. El rojo de marca se confunde con el rojo de alerta.

## Mejora propuesta por Claude (antes de las respuestas; los colores cambiaron con D-069)

- **Menú:** Inicio, Empleados, Asistencia, Incidencias, Horarios, Catálogos, Celulares, Reglas, Bitácora, Administradores. Reportes al final (D-059).
- **Inicio:** "Atención inmediata" primero; después indicadores y gráficas. Cada número abre su lista ya filtrada.
- **Estados del día, excluyentes:** por llegar, presente, en comida, terminó, sin entrada, descanso. Retardo es una marca aparte. Falta solo tras el cierre.
- **Porcentaje:** quienes checaron entrada entre quienes ya debían haber llegado (hora de entrada más tolerancia), sin contar descansos. En días cerrados, entre todos los que debían trabajar.
- **Incidencia:** calculada por el sistema; su revisión (revisada, corregida) se guarda aparte, con autor y motivo, sin editar la checada.
- **Comparaciones:** en pantalla, dentro de Asistencia.
- **Apariencia:** rojo y negro como marca (D-050), superficies claras, colores de estado propios siempre con texto o ícono. Pulso único y breve al pasar el cursor, al enfocar con teclado o al tocar; desactivado si el dispositivo pide menos movimiento. Gráficas con separación y esquinas redondeadas, sin recursos externos.

## Historial

- **2026-12-01** Petición original: el usuario entrega `dashboard.txt` y pide analizarlo, comprobar que concuerde con lo existente, mejorarlo y preguntar por las anomalías. Sin código todavía (D-056).
- **2026-12-01** Respuestas del usuario. Cambios: antes supervisor, ahora solo administradores; antes rojo y negro, ahora blanco y grises con modo claro y oscuro; antes reportes por zona, empresa y estado, ahora por zona, ciudad y servicio; se descartan permisos y vacaciones; se agrega el botón de duda. La lista "Contraste" y "Anomalías" refleja la propuesta original.
- **2026-12-01** Diseño navegable `diseno/panel-administrador.html`, con datos ficticios, por aprobar. Las semillas de la base van con la programación, porque zona y ciudad aún no existen en el modelo.
- **2026-12-01** Cambio: antes no se capturaban vacaciones, ahora sí; antes una empresa, ahora tres; D-071 a D-077. Se agregan al diseño, junto con el botón "Tengo una duda" en `diseno/pantallas-empleado.html`.
- **2026-12-01** Cambio: antes una empresa por servicio (supuesto), ahora la empresa va en la persona. D-078 a D-082, aplicadas al diseño.
- **2026-12-01** El usuario aprueba el diseño y autoriza la parte 1 (D-083).
- **2026-12-02** El usuario pide que todos los casos aislados del cálculo se puedan corregir desde el panel (D-088).
- **2026-12-02** Parte 3 (base del panel: acceso con segundo factor y regreso al panel tras entrar, menú con secciones "Próximamente", modo automático, claro y oscuro, cabeceras estrictas en /panel/) programada; la sesión se cortó por apagado de la laptop antes del commit. Al retomar: corregido el menú lateral que cortaba "Próximamente" en escritorio y el mes con mayúscula; prueba nueva de desborde del menú (comprobado que falla sin el arreglo). pytest 599/599, navegador 267 + panel 39 sin fallos, ruff y mypy sin errores. Falta la revisión independiente y el commit (requiere autorización).
- **2026-12-02** El usuario autoriza revisión y commit. Revisión independiente: sin bypass, open redirect ni CSRF; dos hallazgos medios y dos bajos, corregidos: 404 para quien no es administrador (D-089), el regreso al panel se guarda una sola vez (no alarga la sesión con solo contraseña), se descarta al entrar con respaldo o al configurar la app, menú del celular con el fondo inerte; pruebas nuevas comprobadas con mutaciones. pytest 603/603, navegador 267 + panel 41, ruff y mypy sin errores.
- **2026-12-03** Revisión independiente de la parte 4 (0 altas, 1 media, 5 bajas). Cambio pedido por el usuario: además de corregir la zona horaria, toda consulta de historial (Inicio, Asistencia, mes del empleado) y toda exportación lleva una nota de que cada día se cuenta y cierra en la hora local de su puesto (D-090). Enlaces del Inicio (D-091); nombre en la URL, pendiente del despliegue (D-092).
- **2026-12-03** Primera prueba en vivo del usuario (datos inventados). Entró al admin de Django, que solo muestra celulares y no enlaza a `/panel/`. Comentarios: "necesito que sea un solo panel para todo, por empresa, por las zonas como las catalogamos"; "el diseño es muy pobre, muy feo"; le gustó la autenticación. Pendiente: confirmar si lo dijo del admin de Django o también de `/panel/`.
- **2026-12-03** El usuario abre `/panel/`: "me gusta lo que veo en ese panel, continuemos". Lo feo era el admin de Django. Pide documentar en Obsidian todo lo que se hace, corrige y cambia.
- **2026-12-03** Parte 5a escrita: registrar y cancelar vacaciones y corregir checadas del celular (ajustar u anular) desde el panel del empleado, con confirmación y bitácora (D-095). Corrección propia durante el desarrollo: el motivo se validaba contando letras y la base exige 3 seguidas; un motivo como "a b c" habría dado error 500. Verificación: pytest 732/732, navegador 267 + panel 213, ruff y mypy sin errores. Revisión independiente: 0 altas, 5 medias, 7 bajas; corregidas las medias y 3 bajas (D-096). Verificación final: pytest 743/743, navegador 267 + panel 213, ruff y mypy sin errores. Commit local.
- **2026-12-03** El usuario autoriza subir la 5a ("sí, súbelo y sigue con la 5b"): `d193055` en GitHub.
- **2026-12-03** Parte 5b escrita (D-097): pantalla "Registro manual" (menú, botón en Inicio y en el panel del empleado, y por día en su historial), con confirmación que muestra los datos de la persona. El registro manual guarda puesto, zona, fuera de puesto y ubicación (migración `registros.0004`, la base lo exige) y se puede ajustar o anular desde "Corregir". Hallazgo propio en pruebas: la restricción de la base dejaba pasar un registro manual sin zona o sin tipo (en SQL, `NULL IN (...)` no rechaza); corregido con `IS NOT NULL` y prueba. Doble envío de vacaciones: aviso "ya estaban guardadas". Verificación: pytest 791/791, navegador 267 + panel 251, ruff y mypy sin errores.
- **2026-12-03** Revisión independiente de la 5b y correcciones (D-098), con batería de anomalías pedida por el usuario (doble registro, registro distinto, números en lugar de letras). pytest 837/837, navegador 267 + panel 251, ruff y mypy sin errores. Commit y subida autorizados.
- **2026-12-04** El usuario autoriza la 5c ("sí, sigue con la 5c"). Parte 5c escrita (D-099): lista de incidencias con filtros, "Marcar revisada" con comentario (tabla nueva de solo inserción, migración `registros.0005`), enlaces del Inicio. Pruebas: 76 nuevas, con anomalías (comentarios de puros números, signos o invisibles, fechas y datos manipulados, doble envío, regreso a sitios externos). pytest 913/913, navegador 267 + panel 289, ruff y mypy sin errores. Falta la revisión independiente.
- **2026-12-04** Revisión independiente de la 5c (0 altas, 1 media, 4 bajas), corregida (D-100); "Incidencias por revisar" en el Inicio. pytest 924/924, navegador 267 + panel 289, ruff y mypy sin errores. Commit local.
- **2026-12-04** El usuario autoriza la subida: `f0fe1de` en GitHub. Parte 5 completa.
- **2026-12-07** Plan de la parte 6 aprobado (D-101): 3 dudas por día, 10 min para escribir, comentario obligatorio al marcar atendido. Cambio: antes el botón de duda aparecía también tras la salida ("Jornada terminada", diseño aprobado), ahora no se permite después de la salida (motivo: el trabajador ya no está).
- **2026-12-07** Parte 6a escrita: el subtítulo del celular lleva la empresa de la persona identificada; neutro sin persona. Pruebas: 2 de integración y 20 comprobaciones de navegador (otra empresa en el mismo puesto, nombre con `&` y HTML como texto, respuesta sin empresa o vacía rechazada, título neutro en errores y al regresar). pytest 926/926, navegador 287 + panel 289, ruff sin errores. mypy: 26 errores previos en pruebas de la parte 5 (`test_panel_incidencias.py`, `test_panel_acciones.py`, `test_panel_manual.py`), iguales sin este cambio; la sesión S08 los reportó como "sin errores", probablemente por la caché de mypy compartida entre Docker y la máquina. Especificación v0.13. Falta la revisión independiente.
- **2026-12-07** Revisión independiente de la 6a (0 altas, 0 medias, 3 bajas), corregida (D-102); migración `catalogos.0003`. pytest 929/929, navegador 289 + panel 289, ruff sin errores, mypy con los mismos 26 errores previos. Commit local.
- **2026-12-07** El usuario autoriza la subida de la 6a (`eac7652` en GitHub) y la 6b ("sí, súbelo y sigue con la 6b").
- **2026-12-07** Parte 6b escrita: botón "Tengo una duda" en el celular (solo entre entrada y salida), 10 min para escribir con ficha propia, límite configurable `dudas_por_dia` (inicial 3; migración `configuracion.0004`), tabla de solo inserción `MensajeDuda` (migración `registros.0006`), texto limpio y con al menos una palabra, doble envío idempotente. Error propio encontrado por las pruebas: la limpieza quitaba los saltos de línea en vez de volverlos espacio ("llegó\nmi" quedaba "llegómi"); corregido con prueba de regresión. Pruebas: 53 de integración, 2 de concurrencia real, 57 comprobaciones de navegador (incluye envío real contra el servidor y el límite de 3). pytest 989/989, navegador 344 + panel 289, ruff sin errores, mypy con los 26 previos. Especificación v0.13. Falta la revisión independiente.
- **2026-12-07** Revisión independiente de la 6b (0 altas, 0 medias, 6 bajas), corregida (D-103), incluida la regla de letras compartida que también usaban las partes 5a a 5c. pytest 1014/1014 (incluye 22 de la regla de letras y 3 de concurrencia de dudas), navegador 352 + panel 289, ruff sin errores, mypy con los 26 previos. Commit local.
- **2026-12-07** El usuario autoriza la subida de la 6b (`a1dd734` en GitHub) y la 6c ("sí, súbelo y sigue con la 6c").
- **2026-12-07** Parte 6c escrita: pantalla Mensajes (sin atender primero, sin periodo por omisión, filtros, teléfono para llamar), "Marcar atendido" con comentario obligatorio (tabla de solo inserción `AtencionMensaje`, migración `registros.0007`; candado sobre la persona porque la cuenta de la app no puede bloquear filas de tablas de solo inserción), cuenta en el menú y primer renglón de "Atención inmediata" en el Inicio. Arreglos de presentación vistos en capturas: punto doble tras "a.m." y separador sobrante arriba del primer mensaje. Pruebas: 47 de integración, 1 de concurrencia real, 42 comprobaciones de navegador. pytest 1064, navegador 352 + panel 331, ruff sin errores, mypy con los 26 previos. Falta la revisión independiente.
- **2026-12-07** Revisión independiente de la 6c: sin hallazgos altos. Corregido: (1) orden de los atendidos (salían por fecha de atención, de la más vieja a la más nueva; ahora por envío, la más reciente primero); (2) un carácter nulo en el comentario daba error 500 (el mismo fallo existía antes en motivo de corrección, ubicación del registro manual y comentario de incidencias): la limpieza de la 6b pasa a `comun/texto.limpiar` y la usan las cinco pantallas; (3) la lista ya no carga toda la tabla para paginar; (4) el Inicio cuenta los mensajes una vez. Se deja como en Incidencias y se documenta: los filtros de lugar usan el puesto actual de la persona. Aceptados sin cambio: la prueba de concurrencia también pasa por la restricción única aunque se quite el candado; el aviso de error se lee dos veces con lector de pantalla (igual que Incidencias). pytest 1080, navegador 352 + panel 331, ruff sin errores, mypy con los 26 previos. Commit local.
- **2026-12-07** El usuario autoriza la subida de la 6c (`562866e`) y aprueba el plan de la parte 7: orden 7a a 7f, cambio de puesto con fecha desde, administradores solo ver y desactivar, reglas solo desde hoy.
- **2026-12-07** Parte 7a escrita: Catálogos (empresas y árbol de lugares; agregar, cambiar nombre, desactivar y reactivar con efectos a la vista; candado para que dos administradores no creen el mismo nombre; D-109). Arreglo visto en capturas: el texto secundario quedaba pegado al nombre. Pruebas: 58 de integración, 1 de concurrencia real (comprobado que falla sin el candado: 3 puestos repetidos), 44 comprobaciones de navegador. pytest 1139, navegador 352 + panel 375. Falta la revisión independiente.
- **2026-12-07** Revisión independiente de la 7a (D-110): 0 altas, 2 medias, 6 bajas, todas corregidas; el error 500 por "²" también se corrigió en Incidencias y Registro manual. pytest 1152, navegador 352 + panel 376, ruff sin errores, mypy con los 26 previos. Commit local.
- **2026-12-07** El usuario autoriza la subida de la 7a (`32e541e`). Respuestas al plan de la 7b: nombre completo obligatorio y sin repetir (D-111); cambio de puesto hoy o pasado (D-112); baja con motivo y reversible, con aviso inmediato en el panel (D-113); pide explicar para qué sirve el horario y agrega quitar falta y falta manual ([[P-019 Quitar falta y falta manual]]) y un apartado para registrar la asistencia de varios guardias.
- **2026-12-07** Parte 7b1 escrita: alta y edición de datos del personal, historial de puesto con el cálculo por día en la zona del puesto de ese día, historial de movimientos (D-117; migración `personal.0003`). Comprobado que la prueba de concurrencia de altas falla sin el candado (3 altas repetidas). pytest 1210, navegador 352 + panel 447. Falta la revisión independiente.
- **2026-12-07** Revisión independiente de la 7b1 (D-118): 0 altas, 2 medias, 4 bajas, corregidas (la nota de deshacer baja queda para la 7b2). pytest 1225, navegador 352 + panel 447, ruff sin errores, mypy con los 26 previos. Commit local.
- **2026-12-07** El usuario autoriza la subida de la 7b1 (`8f6fc98`) y pide continuar.
- **2026-12-07** Parte 7b2 escrita: baja, deshacer baja, cambio de puesto, "Movimientos" en el panel del empleado y "Cambios recientes" en el Inicio (D-119). Comprobado que la prueba de concurrencia de deshacer baja contra un alta del mismo nombre falla sin el candado. pytest 1265, navegador 352 + panel 459. Falta la revisión independiente.
- **2026-12-07** Revisión independiente de la 7b2 (D-120): 0 altas, 3 medias, 4 bajas, todas corregidas. pytest 1273, navegador 352 + panel 459, ruff sin errores, mypy con los 26 previos. Commit local.

## Requisito transversal (D-088)

Cada caso aislado que el cálculo marque debe poder resolverlo el administrador desde el panel, con corrección auditada.

- **2026-12-02** El usuario confirma D-089 ("así está bien") y autoriza la parte 4 ("sigue con la parte 4"). Alcance: Inicio, Empleados, panel del empleado y Asistencia, de solo consulta; los botones de partes posteriores (registro manual, vacaciones, corregir, mensajes, incidencias por revisar) no se muestran hasta su parte.
- **2026-12-02** Parte 4 escrita: Inicio, Empleados, panel del empleado y Asistencia; gráficas en SVG con colores por clase (la CSP prohíbe estilos incrustados). Verificación: pytest 676/676, navegador 267 + panel 146, ruff y mypy sin errores. Medición con 1,000 empleados: Inicio 1.7 s, Asistencia 0.5 s, Empleados 0.07 s, ficha 0.02 s. La revisión independiente no se completó (se cayó el internet); commit pendiente.

## Parte 7: plan aprobado (2026-12-07, D-105 a D-108)

- 7a Catálogos; 7b Empleados (alta, edición, baja, cambio de puesto con fecha desde, D-106); 7c Horarios; 7d Celulares (suspender y reactivar); 7e Reglas (solo desde hoy o después, D-108); 7f Bitácora y Administradores (solo ver y desactivar, D-107).
- Una revisión independiente y un commit por subparte.

## Plan de programación

1. Empresas, zonas, ciudades, datos del empleado (sin foto), vacaciones y datos de prueba.
2. Cálculo del día para todo el personal.
3. Base del panel.
4. Inicio, Empleados, panel del empleado y Asistencia.
5. Registro manual, correcciones, incidencias y vacaciones.
6. Botón de duda, título por empresa y Mensajes.
7. Catálogos, celulares, reglas, horarios, bitácora y administradores.
8. Fotos (Pillow).
9. Reportes cifrados.

## Parte 5: plan aprobado (2026-12-03, D-094)

- 5a. Panel del empleado: registrar y cancelar vacaciones; corregir una checada (ajustar la hora o anular) con motivo, sin tocar la original.
- 5b. Registro manual (D-051, D-067): pantalla propia y botón en el Inicio y en el panel del empleado. El modelo `Correccion` necesita puesto, zona horaria y ubicación en texto, y poder corregir un registro manual (D-088): migración.
- 5c. Incidencias: lista de varios días con filtros y "Marcar revisada" con comentario (modelo nuevo, solo inserción). Revisar no cambia la checada.
- Todo con confirmación antes de guardar, bitácora (D-058), formularios del servidor que funcionan sin JavaScript (la CSP prohíbe código incrustado) y una revisión independiente y un commit por subparte.
- Fuera de la parte 5: historial de puesto y días sin horario (D-088) van con Horarios y Catálogos (parte 7).
- **2026-12-09** El usuario autoriza subir la 7c (`64839ef`) y aprueba el plan de Horarios con lo recomendado: crear uno nuevo en vez de cambiar horas de uno usado, fecha desde hasta 60 días adelante, sin cambio masivo por ahora (D-124).
- **2026-12-09** Parte de Horarios construida, revisada (D-125, D-126) y en commit local: pantalla Horarios (lista, gráfica por hora de entrada, crear, renombrar, desactivar), historial de horario de solo inserción, "Cambiar horario" y "Asignar horario" con fecha desde. Falta subirla (autorización).
- **2026-12-09** El usuario autoriza subir Horarios (`147f56f`) y aprueba el plan de Celulares con lo recomendado (D-127): suspender y reactivar con motivo, no se cambia de puesto (revocar y activar otro), aviso fijo en el celular suspendido, quitar celulares del admin de Django. Parte construida, revisada (D-128, D-129) y en commit local.
- **2026-12-09** El usuario autoriza subir Celulares (`57837d3`) y aprueba el plan de Reglas con lo recomendado (D-130): festivos como lista de fechas en cada versión (cuentan como descanso), corregir guardando otra versión con la misma fecha (vale la última), confirmación con resumen antes y después. Parte construida, revisada (D-131) y en commit local.
- **2026-12-09** El usuario autoriza subir Reglas (`5e388a7`) y pide terminar Bitácora y Administradores. Plan aprobado con lo recomendado (D-132): bitácora con filtros de periodo, administrador y tipo, y cada renglón con enlace; administradores con uso y seguridad, desactivar con motivo y código de la app, no a uno mismo ni al último. Construido, revisado (D-133) y en commit local. Con esto la parte 7 del panel está completa.
