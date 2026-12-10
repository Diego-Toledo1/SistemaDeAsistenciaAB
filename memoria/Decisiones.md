---
tipo: decisiones
actualizado: 2026-11-27
---

# Decisiones

Registro cronológico. Las decisiones nuevas van **al final**. Si una decisión cambia otra, la anterior no se borra: se marca ~~tachada~~ y se enlaza la que la reemplaza. Todas están **sujetas a aprobación del jefe**.

## 2026-11-26

- **D-001** Nombre del sistema: "Registro de asistencia para personal de A&B Servicios de Seguridad Privada y Limpieza".
- **D-002** El empleado solo registra entrada, salida y hora de comida. → [[P-001 Registro de entrada, comida y salida]]
- **D-003** Exportación en Excel y PDF cifrados con AES-256. → [[P-006 Exportación cifrada Excel y PDF]]
- **D-004** Verificación obligatoria antes de exportar (mínimo 1 min, recorrer el documento y confirmar). → [[P-007 Verificación obligatoria antes de exportar]]
- **D-005** Conservación: desde el primer registro hasta 1 año después de la baja. → [[P-009 Conservación de documentos]]
- ~~**D-006** Servidor en el Dell de la oficina.~~ Reemplazada por D-016.

## 2026-11-27

- **D-007** El celular es del puesto y se comparte entre varios empleados. → [[P-002 Identificación del empleado]]
- ~~**D-008** El empleado escribe su nombre y elige de una lista de sugerencias.~~ Reemplazada por D-009.
- **D-009** El empleado escribe su **nombre completo a mano, sin sugerencias**. Motivo: con una lista podría tocar el nombre de otra persona. El filtro con sugerencias solo va en el panel administrativo. → [[P-002 Identificación del empleado]]
- **D-010** PIN: queda pendiente de evaluar. Sin foto.
- **D-011** Jornada de 8 h en total, con la hora de comida **dentro** de las 8 h. → [[P-003 Hora de comida obligatoria]]
- **D-012** Tolerancia de 15 min; descanso solo los domingos; se registran faltas y retardos. → [[P-004 Faltas y retardos]]
- **D-013** 4 administradores.
- **D-014** Un reporte por zona, por empresa y por estado. Contraseña una por mes, generada por el sistema; el administrador la guarda fuera del sistema. → [[P-006 Exportación cifrada Excel y PDF]]
- ~~**D-015** Publicar con Cloudflare Tunnel.~~ Descartada: deja el sistema visible en internet. Reemplazada por D-016.
- **D-016** Sistema en **VPS de Vultr** con acceso solo por **VPN WireGuard**; el Dell queda para acceso desde la oficina y respaldos. → [[P-010 Infraestructura y acceso privado]]
- **D-017** La memoria del proyecto se lleva en Obsidian (esta carpeta) con la skill `memoria-obsidian`. → [[P-011 Memoria del proyecto en Obsidian]]
- **D-018** El servidor WireGuard corre **en el VPS**, no en el Dell. El Dell se conecta como un dispositivo más (respaldos y acceso desde la oficina). → [[P-010 Infraestructura y acceso privado]]
- **D-019** Todo el código sigue la skill `buenas-practicas` (estándares de ingeniería y seguridad basados en OWASP ASVS y NIST SSDF); las reglas que no se pueden saltar también van en `CLAUDE.md`. → [[P-013 Skill de buenas prácticas]]
- **D-020** Regla de comida: **opción B**. El empleado puede regresar antes de 60 min; si comió menos de 60 min o no marcó comida, queda como incidencia en el reporte. → [[P-003 Hora de comida obligatoria]]
- **D-021** Comer **más de 60 min** también es incidencia (complementa D-020). → [[P-003 Hora de comida obligatoria]]
- **D-022** La hora de comida **no tiene tolerancia** (59 o 61 min ya son incidencia); queda configurable con valor 0. → [[P-003 Hora de comida obligatoria]]
- **D-023** En git entra `memoria/`; `.obsidian/` queda fuera (configuración personal de Obsidian). → [[P-014 Fase 1 estructura y modelo de datos]]
- **D-024** ~~Empresa y Servicio son **dos niveles** del catálogo. Provisional: cambiará cuando la empresa entregue empleados, zonas y catálogos.~~ Reemplazada por D-075. → [[P-014 Fase 1 estructura y modelo de datos]]
- **D-025** Un solo botón por estado: TRABAJANDO → "Salir a comer" → "Regresar de comer" → "Salida". La comida se marca antes de poder marcar la salida. → [[P-001 Registro de entrada, comida y salida]]
- **D-026** Solo turnos de día por ahora: un horario no puede cruzar la medianoche. → [[P-004 Faltas y retardos]]
- **D-027** Los minutos se cuentan como se ven en el reloj (HH:MM, sin segundos): 07:15:59 es a tiempo; 12:00:50 → 13:00:10 son 60 min de comida. → [[P-004 Faltas y retardos]]
- **D-028** Un empleado puede checar en el celular de otro puesto: se registra con el puesto donde checó y queda la incidencia "checó fuera de su puesto" para revisión. → [[P-015 Fase 2 celular del puesto]]
- **D-029** Homónimos (provisional): se desempata con el puesto del celular; si siguen empatados, mensaje "Pide ayuda al administrador" y no se registra nada. → [[P-002 Identificación del empleado]], [[P-015 Fase 2 celular del puesto]]
- **D-030** Sin conexión no se registra ninguna checada (la hora la pone el servidor); el celular muestra un mensaje grande para intentar otra vez. → [[P-001 Registro de entrada, comida y salida]], [[P-015 Fase 2 celular del puesto]]
- ~~**D-031** Mientras no exista el panel del administrador, los códigos de activación y la revocación de celulares se hacen desde el admin de Django, auditados en la bitácora. → [[P-015 Fase 2 celular del puesto]]~~ Reemplazada por D-127.

## 2026-11-30

- **D-032** Límite al activar un celular: 10 códigos malos en 10 min desde la misma IP bloquean 10 min (configurable). → [[P-015 Fase 2 celular del puesto]]
- **D-033** Entrada del administrador: 5 fallos bloquean esa cuenta 15 min y se libera sola (configurable); queda en la bitácora. → [[P-015 Fase 2 celular del puesto]]
- **D-034** Segundo factor obligatorio para todo administrador, con app de códigos de 6 dígitos (`django-otp`), antes del commit de la parte 2. → [[P-015 Fase 2 celular del puesto]]
- **D-035** Si el administrador pierde el celular del segundo factor, entra con un código de respaldo de un solo uso. → [[P-015 Fase 2 celular del puesto]]
- **D-036** Los celulares de un puesto inactivo dejan de entrar de inmediato; si el puesto se reactiva, vuelven sin código nuevo. → [[P-015 Fase 2 celular del puesto]]
- **D-037** Revocar celulares pide confirmación mostrando la lista. → [[P-015 Fase 2 celular del puesto]]
- **D-038** Un código de activación nuevo no anula los anteriores sin usar del mismo puesto. → [[P-015 Fase 2 celular del puesto]]
- **D-039** Cambiar la app del segundo factor o generar respaldos pide otra vez un código vigente, aunque la sesión esté abierta. → [[P-015 Fase 2 celular del puesto]]
- **D-040** Códigos incorrectos de la app del segundo factor: rige D-033 (5 fallos, 15 min) más un tope de 20 fallos en 24 h por cuenta; al alcanzarlo la app no se acepta durante 24 h y se entra con un código de respaldo, que se cuenta aparte. Un acceso correcto no reinicia el tope. Sustituye la espera propia de `django-otp`. Todo configurable. → [[P-015 Fase 2 celular del puesto]]
- **D-041** Cuentas de administrador: contraseña temporal distinta por persona, generada por el sistema, de un solo uso y con vencimiento de 24 h; cambio obligatorio al primer acceso; mínimo de 10 caracteres, configurable. Por ahora las cuentas se crean solo desde el servidor. Se implementa en el commit siguiente al de la parte 2. → [[P-016 Alta y contraseña de administradores]]
- **D-042** La documentación, el código, la interfaz y los mensajes de commit no llevan emojis; el registro se redacta como reporte técnico. Los estados se escriben con texto: [Decidido], [Pendiente], [Propuesta]. → [[P-013 Skill de buenas prácticas]]
- **D-043** Nombres no encontrados: 20 en 10 min bloquean ese celular 2 min (antes 10 y 10; motivo: no dejar al puesto sin checar). Configurable. → [[P-015 Fase 2 celular del puesto]]
- **D-044** Tiempo mínimo de 5 min entre dos checadas de la misma persona; mientras tanto se muestra su última checada en lugar del botón. Configurable en las reglas. → [[P-001 Registro de entrada, comida y salida]]
- **D-045** Si el nombre lo tienen dos o más empleados activos, la pantalla muestra nombre y puesto (complementa D-029). → [[P-002 Identificación del empleado]]
- **D-046** Cada checada guarda la zona horaria de su puesto en ese momento. → [[P-004 Faltas y retardos]]
- **D-047** El dashboard del administrador se trabaja con las skills `senior-architect`, `frontend-design`, `senior-frontend`, `code-reviewer` y `vulnerability-scanner` como manual. → [[Manual de skills del dashboard]], [[P-005 Dashboard del administrador]]
- **D-048** Si la señal se corta después de enviar, la pantalla dice "No pudimos confirmar tu registro" y permite comprobarlo con la misma solicitud, sin duplicar (precisa D-030). → [[P-015 Fase 2 celular del puesto]]
- **D-049** Pantallas del empleado: colores negro y rojo, título "Registro de asistencia y salida - Servicios de Seguridad Privada y Limpieza", hora de 12 horas con a.m. y p.m. (3:00 p.m.) y textos sin mayúsculas sostenidas. → [[P-015 Fase 2 celular del puesto]]
- **D-050** Panel del administrador: diseño fluido y limpio, ~~colores principales rojo y negro~~ (colores reemplazados por D-069), filtros y dashboard. Antes de construirlo, Claude presenta el contenido completo para ajustarlo con el usuario. → [[P-005 Dashboard del administrador]]
- **D-051** El administrador puede registrar desde el panel, de forma manual, las horas de un guardia; esos registros aparecen en los reportes, con su zona. Requisito firme del usuario. → [[P-017 Registro manual desde el panel]]
- **D-052** No se registra personal real mientras la aplicación esté en desarrollo. Los datos reales entran cuando el flujo sea correcto y las pruebas correspondientes hayan pasado. → [[Contexto]]
- **D-053** Playwright, solo para desarrollo, para verificar pantallas en navegador. → [[Manual de skills del dashboard]]
- **D-054** Si una checada no se puede confirmar, tras dos "Comprobar" fallidos la pantalla ofrece "Salir sin confirmar", que no afirma que no se registró (complementa D-048). → [[P-015 Fase 2 celular del puesto]]
- **D-055** PWA: todos los celulares son Android; nombre bajo el ícono "Asistencia A&B"; ícono provisional en negro y rojo hasta tener el logo. → [[P-015 Fase 2 celular del puesto]]
- **D-056** Panel del administrador: **antes de escribir código, Claude avisa al usuario y espera sus indicaciones exactas** sobre cómo gestionarlo (refuerza D-050). → [[P-005 Dashboard del administrador]]

## 2026-12-01

- **D-057** Zona (provisional): por lo regular zona, ciudad y servicio; ejemplo: zona Morelos, ciudad Cuernavaca, servicio INEGI. Los datos reales se asignan cuando la empresa los entregue; mientras tanto, semillas con datos de prueba. → [[P-005 Dashboard del administrador]]
- **D-058** Los 4 administradores pueden hacer todo. Todas sus acciones van a la bitácora (quién, qué y cuándo), con filtros. La bitácora no aparece en los reportes de asistencia. → [[P-005 Dashboard del administrador]]
- **D-059** Los reportes en Excel y PDF van después de la primera etapa del panel. → [[P-005 Dashboard del administrador]], [[P-006 Exportación cifrada Excel y PDF]]
- **D-060** El panel se usa en computadora, tableta y celular. → [[P-005 Dashboard del administrador]]
- **D-061** Solo administradores: no hay supervisores en el sistema. El panel se compone del tablero general y del panel del empleado (información e historial de asistencia). → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-062** El panel usa zona, ciudad, servicio y puesto; sin departamentos ni sucursales (precisa D-057). → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-063** Después de registrar su entrada, el empleado tendrá en el celular un botón de duda o asistencia para enviar un mensaje que aparece en el panel. → [[P-018 Propuesta de paneles RH y supervisor]], [[P-015 Fase 2 celular del puesto]]
- **D-064** (vacaciones: reemplazada por D-072) El sistema solo registra entradas, salidas y comida: no captura permisos, vacaciones, incapacidades ni faltas justificadas. → [[P-004 Faltas y retardos]]
- **D-065** La suspensión es del celular, no de la persona: un celular suspendido no puede checar. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-066** Datos del empleado: "número personal", nombre, edad, género, foto, zona, ciudad, servicio y puesto. Ningún documento personal. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-067** El registro manual pide empleado, puesto, fecha, tipo, hora y motivo, muestra los datos de D-066 y lleva ubicación en texto. → [[P-017 Registro manual desde el panel]]
- **D-068** Reportes por zona, ciudad y servicio (antes zona, empresa y estado): diario, semanal, mensual y anual, cifrados y con verificación previa. Por guardia: comida sí o no y a qué hora, incidencias con casilla sí o no, y ubicación en texto. → [[P-006 Exportación cifrada Excel y PDF]], [[P-012 Ubicación en el reporte]]
- **D-069** Panel en blanco y grises suaves, con modo claro y oscuro (reemplaza el rojo y negro de D-050 solo en el panel). Bordes y animaciones suaves, pulso al pasar el cursor, gráficas con separación. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-070** Se dimensiona para 500 a 1,000 empleados por ahora. → [[Contexto]]
- **D-071** Se guarda el número personal del guardia o empleado (interpretado como teléfono personal, por confirmar) y la fecha de nacimiento; la edad se calcula (precisa D-066). → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-072** El administrador registra las vacaciones en Empleados, con fecha inicial y final; esos días no cuentan como falta (reemplaza a D-064 en vacaciones; lo demás de D-064 sigue). → [[P-004 Faltas y retardos]]
- **D-073** Las dudas no se responden en el celular: se llama al empleado desde el número de la empresa y el mensaje se marca como atendido (precisa D-063). → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-074** La ubicación del reporte va solo en texto. Origen supuesto: la dirección del puesto (precisa D-068). → [[P-012 Ubicación en el reporte]]
- **D-075** Zona y ciudad sustituyen a Estado y a la empresa cliente (reemplaza a D-024). El sistema atiende a tres empresas: A&B, Shalom y Zabdi; los datos correctos llegan después. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-076** Los celulares se pueden suspender y reactivar; revocar queda para robo o pérdida (precisa D-065). → [[P-015 Fase 2 celular del puesto]]
- **D-077** Habrá aviso de privacidad para la foto y los datos del empleado. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-078** En un mismo lugar puede haber personal de dos empresas. La empresa pertenece a la persona, no al servicio ni al puesto (precisa D-075). → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-079** Los 4 administradores ven las tres empresas. Cada reporte es de una sola empresa, con su logo, además de zona, ciudad y servicio (precisa D-068). → [[P-006 Exportación cifrada Excel y PDF]]
- **D-080** El título del celular cambia según la empresa. Por D-078, en el diseño se muestra la de la persona identificada; antes de escribir el nombre, el título es neutro (aprobado por el usuario, D-083). → [[P-015 Fase 2 celular del puesto]]
- **D-081** Checar en vacaciones se permite y queda como incidencia. → [[P-004 Faltas y retardos]]
- **D-082** Pillow autorizado para validar la foto, reducirla y quitarle los metadatos; las fotos se tratan con todo el cuidado de seguridad. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-083** El usuario aprueba el diseño del panel y del botón de duda, incluido el título del celular, y autoriza programar la parte 1 (empresas, zonas, ciudades, datos del empleado sin foto, vacaciones y datos de prueba). Sin aprobación del jefe todavía. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-084** `manage.py` usa por omisión la configuración de producción (antes, la de desarrollo); Docker Compose sigue pasando la de desarrollo. Los datos inventados exigen además modo de desarrollo. Motivo: hallazgo alto de la revisión independiente. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-085** Registrar vacaciones sobre días con checadas se permite, por D-081 (Claude había agregado un rechazo no pedido; se quitó). Mover el ingreso o la baja exige cancelar antes las vacaciones que queden fuera. → [[P-004 Faltas y retardos]]

## 2026-12-02

- **D-086** El usuario confirma ("si es así", interpretado por Claude): el número personal es el teléfono personal; la ubicación en texto es la dirección del puesto; el cambio de empresa se trata como baja y alta nueva. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-087** La parte 2 sigue con solo turnos de día (D-026) porque los turnos de noche o de 24 h siguen sin respuesta; el cálculo queda preparado para ampliarlo. → [[P-004 Faltas y retardos]]
- **D-088** Todo caso aislado debe poder resolverlo el administrador desde el panel: anomalías (secuencia con huecos, horas desordenadas), checadas en vacaciones, días sin horario o sin reglas, ajustar o anular un registro manual, y el puesto (con su zona horaria) que vale para días pasados. Siempre como corrección auditada, sin borrar ni editar el original (CLAUDE.md). Requisito del usuario. → [[P-018 Propuesta de paneles RH y supervisor]], [[P-017 Registro manual desde el panel]]
- **D-089** El panel responde 404 a quien no es administrador o no ha puesto su contraseña, en lugar de mandarlo a la entrada del admin: así no revela la ruta del admin, que no debe ser obvia (control de seguridad existente). El administrador entra por la ruta del admin y luego abre `/panel/`. Hallazgo medio de la revisión independiente de la parte 3; propuesto por Claude, reversible si el usuario prefiere una entrada propia del panel. Confirmada por el usuario el 2026-12-02 ("así está bien"). → [[P-018 Propuesta de paneles RH y supervisor]]

## 2026-12-03

- **D-090** Zona horaria en las consultas: una fecha elegida en Asistencia se muestra tal cual, aunque sea hoy en el centro, y se admite hasta el día más adelantado entre las zonas (antes, la fecha de hoy del centro se trataba como "hoy de cada puesto" y un día ya cerrado en Cancún no se podía consultar cerca de la medianoche). Las gráficas de días anteriores del Inicio solo incluyen días cerrados en el puesto de todos. Por petición del usuario, Inicio, Asistencia, el historial del empleado, toda consulta de historial y toda exportación llevan una nota de que cada día se cuenta y cierra en la hora local de su puesto. Hallazgo medio de la revisión independiente de la parte 4. → [[P-018 Propuesta de paneles RH y supervisor]], [[P-006 Exportación cifrada Excel y PDF]]
- **D-091** Inicio: el porcentaje de asistencia y "Retardos de hoy" llevan a Asistencia filtrada; "Servicios con más faltas" e incidencias de la semana quedan sin enlace hasta que exista una pantalla de varios días, y la especificación se precisa en ese sentido (hallazgo bajo de la revisión). → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-092** El nombre buscado en el panel sigue viajando en la dirección de la página (GET); al desplegar se desactiva o filtra el registro de consultas de `/panel/` en el proxy (hallazgo bajo de la revisión). → [[P-010 Infraestructura y acceso privado]]
- **D-093** Segunda revisión independiente de la parte 4 (correcciones): sin altas ni medias. Riesgo aceptado: un POST anónimo a `/panel/` responde 403 por CSRF (el middleware corre antes de la vista), así que confirma que `/panel/` existe; no revela la ruta del admin (D-089) y el sistema solo se ve por VPN. Quedan documentados como casos de borde sin corregir: un empleado dado de baja en otra zona puede retrasar una o dos horas el último día de las gráficas del Inicio (conservador), y la comparación de Asistencia en modo hoy usa la semana anterior del centro. El calendario conserva "Vacaciones" en el título si el empleado checó en vacaciones. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-094** El usuario aprueba el plan de la parte 5 en tres subpartes (5a vacaciones y correcciones en el panel del empleado; 5b registro manual; 5c incidencias con revisión). El admin de Django se queda como está (el usuario lo confundió con el panel central). No se pidió mandar a `/panel/` al terminar de entrar: sigue como propuesta. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-095** Parte 5a, criterios de Claude dentro del plan aprobado (reversibles): las correcciones piden un paso de confirmación; las vacaciones se guardan desde su formulario (como en el diseño) y su cancelación pide confirmación. La hora ajustada se interpreta en la zona y el día de la checada (D-046) y no puede ser futura ni romper el orden; solo se anula la última de la secuencia; anular no se deshace y se repara con un registro manual (responde en parte el pendiente "si un administrador anula por error"). El motivo exige al menos una palabra de 3 letras, igual que la restricción de la base; la bitácora no guarda el motivo. Solo se corrigen checadas del celular; los registros manuales, en la parte 5b. → [[P-018 Propuesta de paneles RH y supervisor]], [[P-001 Registro de entrada, comida y salida]]
- **D-096** Revisión independiente de la parte 5a (0 altas, 5 medias, 7 bajas). Corregido: (1) la confirmación lleva una huella de las checadas del día y al guardar se compara bajo candado, así un doble clic o una corrección de otro administrador en medio no guardan algo distinto de lo confirmado; un ajuste a la hora que ya vale se rechaza; (2) horario de verano: una hora que el cambio salta o repite se rechaza con mensaje (Tijuana, Juárez, Ojinaga, Matamoros); (3) cada checada muestra su zona horaria y la hora se pide en esa zona (antes la pantalla mostraba la del puesto actual); (4) un día con varias checadas desordenadas se puede arreglar paso a paso: se acepta un ajuste que reduce el desorden; (5) el motivo exige 3 letras o números seguidos (sin caracteres invisibles); (6) el candado ya no bloquea el puesto; (7) al anular una checada de la jornada en curso se avisa que el celular no dejará volver a marcarla ese día. Quedan para decidir o para la 5b: tope de duración de las vacaciones (regla de negocio), si se bloquea anular en la jornada en curso, una checada sustituida por un registro manual se ofrece como vigente (5b), mensaje confuso en el doble envío de vacaciones. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-097** Parte 5b (registro manual), criterios de Claude dentro del plan aprobado (reversibles): el registro manual guarda puesto, zona horaria del puesto, si fue fuera de su puesto y la ubicación en texto (antes solo tipo y hora, con la zona del puesto actual); la base lo exige. Ajustar o anular puede apuntar a un registro manual. El empleado se elige de una lista con servicio, puesto y número; el nombre solo basta si es único. Mientras no exista la dirección del puesto (parte 7), la ubicación se propone con puesto, servicio y ciudad y el administrador la puede cambiar. No se puede registrar un tipo que ya existe ese día ni saltarse pasos: se corrige el existente o se registra primero lo que falta. La migración se detiene si ya hubiera registros manuales (no se inventan datos). → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-098** Revisión independiente de la parte 5b (1 alta, 2 medias, 4 bajas). Corregido: (1, alta) el celular no contaba los registros manuales y volvía a ofrecer la entrada ya registrada a mano; una checada posterior por error sustituía al registro manual. Ahora cuenta los registros manuales vigentes del día en su zona; si se anulan, vuelve a ofrecerlos. (2) Dos checadas del mismo tipo no se podían arreglar sin anular lo posterior; ahora se puede anular cualquiera de las dos. (3) La migración `registros.0004` también se detiene al revertir si hay registros manuales. (4) Aviso correcto al anular un registro manual de hoy. (5) Doble envío del registro manual: aviso "ya estaba guardado". (6) Botón por día solo hasta hoy y dentro del periodo laboral. Aceptado y documentado: (7) la base no exige por sí misma que una corrección de registro manual apunte a un AGREGAR del mismo empleado; lo garantiza el servicio y no hay otra vía de escritura (sin admin de correcciones). A petición del usuario ("números en vez de letras"): el motivo y la ubicación exigen una palabra con letras; también aplica al motivo de las correcciones de la 5a. Pruebas nuevas tras la revisión: 46, de ellas 40 de anomalías (doble y triple envío, mismo tipo con otra hora u otro puesto, números en lugar de letras, formatos de fecha y hora distintos, espacios, invisibles, textos largos, versión manipulada, campos de más). → [[P-017 Registro manual desde el panel]]

## 2026-12-04

- **D-099** Parte 5c (incidencias), criterios de Claude dentro del plan aprobado y del diseño aprobado (reversibles): la revisión es un registro de solo inserción por persona, día e incidencia (no se repite; un doble envío avisa "ya estaba revisada"); comentario obligatorio con al menos una palabra con letras, hasta 200 caracteres (como en el diseño); periodo por omisión de 7 días hasta hoy y tope de 31 días por rendimiento; la revisión se conserva aunque el día cambie después; no se marca una incidencia que ya no aparece. "Marcar revisada" es una pantalla propia (no ventana emergente: la CSP prohíbe código incrustado) que vuelve a la lista con los mismos filtros. Los enlaces de varios días del Inicio llevan a Incidencias (completa D-091). Arreglo de estilo de paso: los subtítulos dentro de datos (p. ej. "No es su puesto" en la confirmación del registro manual) se veían pegados al texto. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-100** Revisión independiente de la parte 5c (0 altas, 1 media, 4 bajas). Corregido: (1, media) las cuentas de pendientes y revisadas no respetaban el filtro de incidencia (al llegar del Inicio con "Retardo: 3" decía "40 pendientes"); (2) con solo "desde" el periodo se recortaba hacia atrás; ahora corre hacia adelante y los avisos se juntan; (3) el mensaje "ya no aparece" salía dos veces, y "ya revisada" ahora se comprueba antes que el comentario; (4) el error del comentario queda ligado al campo para lectores de pantalla; (5) quien checó fuera de su periodo laboral no aparecía en la lista. Agregado del diseño aprobado que faltaba: "Incidencias por revisar" en el Inicio (7 días, misma cuenta que la lista). Pruebas nuevas: concurrencia real de "Marcar revisada" (6 hilos, se guarda una), consultas constantes en la lista, incidencia del día en curso, el número del Inicio igual al de la lista. Criterios que siguen (para confirmar): el filtro ofrece las 13 incidencias (el diseño mostraba 9; las anomalías se agregaron después por D-088) y el periodo por omisión es de 7 días naturales (el diseño: 6 laborales y hoy). Los días que no se pudieron calcular no se listan como incidencias. → [[P-018 Propuesta de paneles RH y supervisor]]

## 2026-12-07

- **D-101** Plan de la parte 6 aprobado por el usuario, en tres subpartes con revisión y commit cada una: 6a título del celular según la empresa de la persona identificada (D-080); 6b botón "Tengo una duda"; 6c pantalla Mensajes con "Marcar atendido" y "Mensajes sin atender" en el Inicio. Respuestas del usuario: hasta 3 dudas por persona al día (configurable); 10 minutos para escribir la duda, con un permiso aparte que no sirve para checar; la duda solo se puede enviar con entrada registrada y **sin salida**: después de la salida ya no (motivo del usuario: "la salida se supone que ya no está el trabajador"). Cambia el diseño aprobado (D-083), que ofrecía el botón en "Jornada terminada". Al marcar atendido, el usuario dijo que "las dos cosas están bien" (comentario o solo clic); Claude aplica su propuesta: comentario obligatorio, como en Incidencias (reversible). Mensajes y su atención, de solo inserción; el texto no va a logs ni a bitácora. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-102** Revisión independiente de la parte 6a (0 altas, 0 medias, 3 bajas). Corregido: (1) faltaba probar que el título vuelve a neutro tras un error al checar con la persona a la vista (prueba de navegador nueva); (2) una empresa con nombre vacío dejaría sin checar a su personal (el celular rechaza la respuesta sin empresa): restricción en la base `empresa_nombre_no_vacio` (migración `catalogos.0003`). Aceptado sin cambio: (3) el lector de pantalla no anuncia la empresa del título; el título es visual y la pantalla sí anuncia el nombre de la persona. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-103** Revisión independiente de la parte 6b (0 altas, 0 medias, 6 bajas). Corregido: (1) la regla "al menos una palabra con letras" aceptaba números que no son dígitos ("①②③", "²³¹", "ⅠⅡⅢ"); venía de antes y estaba en cuatro lugares (dudas, motivo de correcciones, ubicación del registro manual y comentario de incidencias): ahora es una sola función `comun/texto.py` que cuenta solo letras Unicode; (2) la prueba de medianoche pasaba aunque se quitara la comprobación del día; (3) los avisos de sin conexión y de falla dentro de la duda regresaban al inicio a los 30 s y borraban lo escrito: ahora duran lo que le queda al plazo (mínimo 30 s) y "Intentar otra vez" vuelve al texto con un envío nuevo; (4) el lector de pantalla no oía que quedaba un minuto, y no había contador de caracteres: agregados; (6) cualquier error de la base se reportaba como doble envío: ahora solo el choque de `id_solicitud`; otro es falla del sistema con el nombre de la restricción en el log. Aceptado como pendiente del despliegue: (5) si un INSERT falla, PostgreSQL puede escribir la sentencia con el texto de la duda en su log (igual que la ubicación de las checadas); configurar `log_min_error_statement` en producción. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-104** Revisión independiente de la parte 6c (0 altas, 2 medias, 5 bajas). Corregido: (1) orden de los atendidos (por fecha de envío, la más reciente primero); (2) un carácter nulo en un texto daba error 500 en cinco pantallas: limpieza compartida `comun/texto.limpiar`; (3) paginación sin cargar la tabla; (4) un solo conteo en el Inicio. Se deja: filtros de lugar por el puesto actual (como Incidencias, documentado). Subida como `562866e`. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-105** Plan de la parte 7 aprobado por el usuario, en seis subpartes con revisión y commit cada una: 7a Catálogos (empresas, zonas, ciudades, servicios y puestos: crear, renombrar y desactivar, nunca borrar); 7b Empleados (alta, edición, baja); 7c Horarios (catálogo y asignación con vigencia); 7d Celulares (código de activación, suspender y reactivar D-076, revocar); 7e Reglas (vigentes, historial y versión nueva con motivo); 7f Bitácora con filtros y Administradores. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-106** Cambio de puesto con fecha "desde" (historial de puestos, como los horarios): los días pasados conservan su puesto y zona horaria (resuelve esa parte de D-088). Lleva migración. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-107** Administradores en el panel: solo ver y desactivar, pidiendo el código de la app de quien lo hace. Crear y restablecer contraseña siguen por comando en el servidor. → [[P-016 Alta y contraseña de administradores]]
- **D-108** Una versión nueva de reglas solo puede valer desde hoy o después: no recalcula días pasados. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-109** Parte 7a (catálogos), criterios de Claude dentro del plan aprobado (reversibles): nombre con al menos una letra y sin repetirse entre hermanos sin distinguir mayúsculas ni acentos; nada se cambia de lugar; la zona horaria del puesto se fija en cuanto tiene registros; no se desactiva un lugar con hijos activos ni se reactiva con el padre inactivo; por omisión la lista muestra solo lo activo. Desactivar un puesto deja sin checar a sus celulares (comportamiento que ya existía). → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-110** Revisión independiente de la parte 7a (0 altas, 2 medias, 6 bajas). Corregido: (1, media) un "²" en la dirección daba error 500 (`isdigit()` lo acepta y `int()` no); el mismo fallo existía en Incidencias y Registro manual, corregido también; (2, media) la zona horaria de un puesto se podía cambiar con personas asignadas que checan en otro puesto, y movía el cálculo de sus días pasados: ahora se fija también si tiene personas; (3) el error del nombre aparecía bajo la zona horaria; (4) el doble envío regresaba a la lista sin la zona, y recrear algo recién desactivado se tomaba como doble envío; (5) "que está inactivo" sin el género del lugar; (6) nombres largos sin espacios desbordaban títulos y avisos; (7) la etiqueta de la zona fija apuntaba a un párrafo; (8) dos pruebas probaban menos de lo que decían. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-111** Todos (guardias, limpieza y el administrador en el registro manual) se identifican con el **nombre completo con apellidos**: según el usuario, nadie comparte el nombre completo. El alta lo exigirá completo y no repetido entre el personal activo (precisa D-029 y D-045). → [[P-002 Identificación del empleado]]
- **D-112** El cambio de puesto (D-106) solo con fecha de hoy o pasada. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-113** Baja con fecha y motivo; se puede deshacer con motivo; todo en la bitácora. Acciones como esta deben mostrar de inmediato un aviso en el panel (alcance por definir). → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-114** El personal real entra al sistema al inicio, a mano o **importado desde Excel** (unas 500 personas); desde ahí el sistema reconoce el nombre y la zona, y cada persona checa escribiendo su nombre completo tal como se registró (precisa D-111; no se exige un número de apellidos). Importar desde Excel es una petición nueva. → [[P-002 Identificación del empleado]], [[P-018 Propuesta de paneles RH y supervisor]]
- **D-115** Recuadro "Cambios recientes" en el Inicio: altas, bajas, bajas deshechas, cambios de puesto y faltas quitadas o marcadas de los últimos 7 días, con quién y cuándo (concreta D-113). → [[P-019 Quitar falta y falta manual]]
- **D-116** Nuevo orden de la parte 7, confirmado por el usuario: 7b Empleados; 7c **Registrar asistencia** (todo el personal del día con lo que dice el sistema, y desde ahí registro manual, marcar falta y quitar falta, P-019); después Horarios, Celulares, Reglas, Bitácora y Administradores. Quitar una falta hace que ese día ya no cuente como falta; no hay "falta justificada" (cambia D-064 en ese punto). → [[P-019 Quitar falta y falta manual]]
- **D-117** Parte 7b1, criterios de Claude dentro del plan aprobado (reversibles): el nombre completo lleva al menos nombre y un apellido, solo con letras; el ingreso se registra a lo más 60 días adelante; la fecha de ingreso no se edita por ahora (mueve el historial de puesto y horario); el horario es opcional en el alta ("sin horario por ahora"); los errores de datos se muestran todos a la vez; historial de puesto y de movimientos de solo inserción; la bitácora guarda solo qué campos cambiaron. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-118** Revisión independiente de la parte 7b1 (0 altas, 2 medias, 4 bajas). Corregido: (1) "todos los errores a la vez" no incluía los del formulario ni los de ingreso, empresa, puesto y horario; ahora sí; (2) un nombre con números ("José L0pez") se aceptaba y la persona no la encontraría al escribir su nombre real: ahora solo letras; (3) `aria-describedby` vacío o con espacio; (4) el nombre de alguien con baja de ayer en el centro quedaba libre mientras en Tijuana todavía podía checar: se usa el "hoy" más atrasado de México; (5) el aviso "debe checar con el nombre nuevo" salía aunque solo cambiaran acentos o mayúsculas. Para la 7b2: deshacer una baja debe revisar el nombre repetido bajo el mismo candado. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-119** Parte 7b2, criterios de Claude dentro del plan aprobado (reversibles): la baja es el último día de trabajo (el celular deja de reconocerla al día siguiente), con fecha desde el ingreso y hasta 60 días adelante; no se acepta con checadas vigentes o vacaciones después de esa fecha; una baja no se edita: se deshace y se vuelve a dar; deshacer baja revisa el nombre repetido bajo el mismo candado que el alta (D-118); el cambio de puesto no puede caer después de la baja, y si la persona no tiene historial (datos de antes) se crea primero su puesto actual desde el ingreso; "Cambios recientes" muestra 7 días y los 12 más recientes; con el formulario inválido también se revisa el motivo, para mostrar todos los errores a la vez. → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-120** Revisión independiente de la parte 7b2 (0 altas, 3 medias, 4 bajas). Corregido: (1) el cambio de puesto aceptaba "mañana" en el centro cuando en Cancún ya era ese día, y cambiaba el puesto actual antes de tiempo: ahora la fecha desde es a lo más el "hoy" más atrasado de México; (2) el registro manual marcaba "fuera de puesto" contra el puesto actual: ahora contra el que tenía ese día; (3) una baja podía quedar antes de un cambio de puesto: ahora se rechaza; (4) con una baja futura no se veía "Cambiar de puesto"; (5) un cambio con fecha anterior al último no avisaba hasta cuándo vale; (6) el mensaje del motivo ahora dice "de 3 letras o más" (en las otras pantallas sigue el texto anterior); (7) pruebas más precisas (registro manual después de la baja, puesto inactivo en el servicio, frontera de zonas). → [[P-018 Propuesta de paneles RH y supervisor]]

## 2026-12-09

- **D-121** Plan de la parte 7c aprobado por el usuario: se amplía la pantalla Asistencia (no hay sección nueva) con "Qué dice el sistema", el filtro "Sin registrar" y, por persona, Registro manual, Marcar falta y Quitar falta. Una falta marcada deja el día solo como falta: el retardo y la comida de ese día ya no cuentan ("si el administrador marca la falta es porque tiene suficiente justificación"). Una falta marcada o quitada se puede deshacer con motivo ("volver a lo que dice el sistema"). Tabla de solo inserción; vale la última acción del día. → [[P-019 Quitar falta y falta manual]]
- **D-122** Parte 7c, criterios de Claude dentro del plan aprobado (reversibles): los ajustes de falta se guardan como movimientos del historial de la persona (`FALTA_MARCADA`, `FALTA_QUITADA`, `FALTA_DESHECHA`, con fecha y motivo obligatorios en la base), así salen solos en "Cambios recientes"; solo en días laborales, dentro del periodo, sin vacaciones y que ya empezaron en su puesto; quitar solo cuando el sistema calcula falta (día cerrado sin entrada); marcar solo cuando no es falta; una falta quitada sale del porcentaje de asistencia; si después el día deja de admitir el ajuste (vacaciones, baja, entrada registrada), manda el cálculo y el ajuste solo se deshace; al guardar se compara con el ajuste que vio el administrador (otro en medio = "el día cambió"); doble envío del mismo administrador en 2 min = "ya estaba guardado"; el filtro "Sin registrar" junta sin entrada, falta y salida faltante; una falta marcada hoy sale como "Falta" en "Personal en este momento". → [[P-019 Quitar falta y falta manual]]
- **D-123** Revisión independiente de la parte 7c (0 altas, 1 media, 4 bajas). Corregido:
  - (1, media) La página decía un hecho falso cuando el día ya tenía un ajuste ("registró su entrada" a quien no checó, o "ya cuenta como falta" a quien sí entró). Ahora dice "Ese día ya tiene un ajuste (...). Si quieres cambiarlo, primero deshazlo".
  - (2) Lo que vio el administrador se comparaba solo por tipo: "marcada, deshecha y marcada otra vez" pasaba como sin cambios, y con el motivo vacío el formulario volvía a salir con el estado nuevo sin avisar. Ahora se compara con el último ajuste guardado del día y se avisa también en ese caso.
  - (3) La prueba de la ventana de doble envío no probaba la ventana; se agregó el caso de 1 y 3 minutos.
  - (4) Muchos ajustes de falta escondían altas y bajas en "Cambios recientes" y en el historial de la persona: ahora van en una lista aparte, con su propio límite.
  - (5) Un registro manual no quita una falta marcada: la confirmación y el mensaje lo avisan, con enlace para deshacer el ajuste.
  → [[P-019 Quitar falta y falta manual]]
- **D-124** Plan de la parte de Horarios aprobado por el usuario:
  - Pantalla Horarios: lista con personas por horario y gráfica por hora de entrada; crear, renombrar y desactivar (nunca borrar).
  - Las horas de un horario que ya se usó no se cambian: se crea otro y se cambia a las personas con fecha "desde".
  - "Cambiar horario" por persona, con fecha desde (pasada para corregir, o hasta 60 días adelante) y motivo; queda en su historial y en "Cambios recientes".
  - Historial de horario de solo inserción, como el de puesto.
  - "Asignar horario" donde un día sale sin horario.
  - Sin cambio masivo por ahora ("después, si hace falta").
  → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-125** Parte de Horarios, criterios de Claude dentro del plan aprobado (reversibles):
  - Nombre del horario: al menos una letra, hasta 100 caracteres, sin repetirse (sin distinguir mayúsculas, acentos ni espacios), también contra los inactivos (el error lo dice y sugiere reactivarlo).
  - Horas: solo turnos de día (salida después de la entrada, el mismo día, D-026); jornada de al menos 1 hora; se guardan sin segundos. Un horario "usado" es uno que se asignó alguna vez (aunque nadie lo tenga hoy).
  - Desactivar: deja de salir en el alta y en "Cambiar horario"; quien lo tiene lo conserva. El alta también rechaza en el servidor un horario inactivo.
  - Horario de una persona: desde su ingreso hasta hoy + 60 días, sin pasar de su baja; en la misma fecha vale la última asignación (así se corrige un error sin borrar); el mismo horario que ya tenía ese día se rechaza, salvo doble envío del mismo administrador en 2 min ("ya estaba guardado"). Movimiento `CAMBIO_HORARIO` con motivo obligatorio; la bitácora guarda horario antes, después y fecha, sin el motivo.
  - Al guardar avisa si un cambio programado después lo reemplaza ("vale hasta el día anterior al…").
  - La pantalla Horarios avisa cuántas personas activas no tienen horario hoy, con enlace a Asistencia filtrada por "No se pudo calcular", donde cada una tiene "Asignar horario".
  - Las horas se escriben solo con dígitos 0-9.
  → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-126** Revisión independiente de la parte de Horarios (0 altas, 2 medias, 7 bajas). Corregido:
  - (Media) "Asignar horario" desde un día sin horario ahora propone ese día como fecha "desde" (antes proponía hoy y el día del botón seguía sin calcular).
  - (Media) El aviso "vale hasta el día anterior al…, cuando cambia a…" nombra la asignación que vale en esa fecha, aunque haya correcciones.
  - El horario se bloquea al asignarlo (cambio de horario y alta): si otro administrador lo desactiva en ese momento, se rechaza.
  - En la misma fecha vale la de mayor `id`, no la de hora de creación (no depende del reloj del servidor).
  - El límite de 60 días se cuenta desde el "hoy" de la zona del puesto, como la pantalla.
  - Renombrar un horario usado solo lee el nombre (antes fallaba con uno que termina a las 24:00 o con segundos guardados); un horario no válido guardado fuera del panel ya no tumba la lista.
  - Pruebas: la tabla entra en la prueba general de inmutabilidad (TRUNCATE y permisos) y el orden se prueba con la hora de creación invertida, también en el cálculo.
  - Textos: "Cambios recientes" vacío menciona el horario; los datos de prueba sembrados llevan autor.
  - La migración `personal.0005` queda documentada como no reversible en producción.
  - Sin corregir (bajo): si el horario vigente de una persona no es válido, la ficha dice "Asignar horario" en vez de "Cambiar horario".
  → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-127** Plan de la parte Celulares aprobado por el usuario (2026-12-09), con lo recomendado:
  - Sección "Celulares" del panel: generar código de activación por puesto, suspender y reactivar (D-076), revocar (robo o pérdida).
  - Suspender y reactivar piden motivo obligatorio.
  - Un celular no se cambia de puesto: se revoca y se activa otro con un código del puesto nuevo.
  - Un celular suspendido muestra un aviso fijo ("Este celular está suspendido. Pide ayuda a tu supervisor."), sin botones; al reactivarlo vuelve a funcionar sin código nuevo.
  - Se quitan las pantallas de celulares y códigos del admin de Django (D-031 era provisional): todo desde el panel. Reemplaza a D-031.
  → [[P-018 Propuesta de paneles RH y supervisor]], [[P-015 Fase 2 celular del puesto]]
- **D-128** Parte Celulares, criterios de Claude dentro del plan aprobado (reversibles):
  - Revocar también pide motivo (como suspender y reactivar).
  - Un celular revocado no se suspende ni se reactiva; uno suspendido sí se puede revocar.
  - El celular suspendido sigue pudiendo instalarse y ver "Sin conexión"; la pantalla de activación también muestra el aviso, para no gastar un código en un celular que solo hay que reactivar. Su pantalla comprueba cada 30 s si ya se reactivó.
  - La API responde 423 `suspendido` (distinto del 403 de CSRF que ya usaba el celular para "recargar").
  - La lista muestra la última checada de cada celular (no se usa `ultima_actividad`, que nunca se llenó).
  - Se descartó durante el desarrollo "solo vale el último código del puesto": rompía activar varios celulares del mismo puesto con códigos seguidos (comportamiento ya probado). Un doble clic deja dos códigos válidos de 15 min.
  → [[P-018 Propuesta de paneles RH y supervisor]], [[P-015 Fase 2 celular del puesto]]
- **D-129** Revisión independiente de la parte Celulares (0 altas, 2 medias, 4 bajas). Corregido todo:
  - (Media) Un celular en "Sin conexión" que suspendían mientras tanto se quedaba para siempre diciendo "Todavía no hay conexión": ahora cualquier respuesta de la aplicación (con su CSP, como ya mira el trabajador del celular) cuenta como conexión. Prueba de navegador comprobada quitando el arreglo.
  - (Media) Un reintento de una checada o duda que sí se guardó antes de suspender ahora se confirma (el acceso del celular deja pasar checar y duda a su servicio, que confirma antes de rechazar por suspendido); si quedó sin confirmar, el celular lo dice antes del aviso.
  - El aviso de suspendido renueva la cookie del celular (una suspensión larga no obliga a un código nuevo).
  - "Activos" y el aviso de "el puesto se queda sin celular" no cuentan celulares de puestos inactivos.
  - Todas las fechas de la lista en la hora del puesto.
  - Prueba del código de activación reforzada (ninguna mitad aparece en otras páginas).
  → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-130** Plan de la parte Reglas aprobado por el usuario (2026-12-09), con lo recomendado:
  - Sección "Reglas" del panel: la versión vigente, las programadas y el historial; una versión nueva desde hoy o después (D-108) con tolerancia de entrada, días laborales, comida (duración y tolerancia), tiempo entre checadas, dudas por día y festivos.
  - Festivos: lista de fechas en cada versión; un festivo cuenta como descanso (como ya calcula el sistema). Sigue pendiente con el jefe si se trabajan.
  - Una versión equivocada se corrige guardando otra con la misma fecha desde: vale la última; nada se borra.
  - Antes de guardar se confirma con un resumen de qué cambia (antes y después) y desde cuándo, con motivo obligatorio.
  → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-131** Criterios de Claude en la parte Reglas (se pueden cambiar) y correcciones de la revisión independiente (2026-12-09):
  - "Hoy" para la fecha mínima es el día más adelantado entre las zonas de México (Cancún va adelante): una versión nueva no cambia ningún día pasado en ninguna zona. A lo más un año adelante; hasta 60 festivos.
  - Para corregir, ya no hay una versión única por fecha (migración `configuracion.0005`): vale la creada al último, y el servidor garantiza que `creada_en` siempre crezca aunque el reloj se atrase. Revertir esa migración falla si ya hay fechas repetidas.
  - Si no cambia nada, no se guarda. La bitácora guarda la fecha, qué reglas cambiaron y si reemplaza otra, sin el motivo.
  - Revisión: 1 importante y 3 menores, corregidas todas:
    - Una versión con fecha anterior a otra ya programada vale solo hasta esa otra: ahora la confirmación lo avisa, y la comprobación de "otro administrador en medio" también detecta una versión posterior guardada mientras se revisaba.
    - "Cambiar algo" conserva como casilla los festivos desmarcados.
    - El aviso de fecha mínima explica que es el día de la zona más adelantada.
    - La prueba de navegador ya no depende del estado de la base ni de la hora.
  - Las fechas del panel rechazan dígitos de otros alfabetos (antes los aceptaba `strptime`).
  → [[P-018 Propuesta de paneles RH y supervisor]]
- **D-132** Plan de Bitácora y Administradores aprobado por el usuario (2026-12-09), con lo recomendado:
  - Bitácora: filtros por periodo (por omisión los últimos 7 días), administrador y tipo de acción agrupado (Personal, Asistencia, Horarios, Catálogos, Celulares, Reglas, Accesos y seguridad); la más reciente primero, paginada. Cada renglón dice en español qué se hizo y a quién o a qué, con enlace; el nombre se busca al mostrarlo (la bitácora sigue sin guardar datos personales ni motivos).
  - Administradores (D-107): lista con usuario, estado, último acceso, app de códigos configurada, códigos de respaldo restantes y enlace a sus acciones en la bitácora. Desactivar pide motivo y el código de la app de quien lo hace; no a uno mismo ni al último administrador activo; cierra al momento sus sesiones abiertas. Crear, restablecer contraseña y reactivar siguen por comando en el servidor.
  → [[P-018 Propuesta de paneles RH y supervisor]], [[P-016 Alta y contraseña de administradores]]
- **D-133** Criterios de Claude en Bitácora y Administradores (se pueden cambiar) y correcciones de la revisión independiente (2026-12-09):
  - Bitácora: solo lectura, 25 por página, hora del centro de México; "Sistema y servidor" como opción del filtro de administrador; las acciones sin texto salen tal cual en "Otros". Una prueba revisa que toda acción escrita en el código tenga su texto en español.
  - Administradores: al desactivar sirve también un código de respaldo (se gasta). Reactivar es un comando nuevo (`reactivar_administrador usuario --motivo "..."`) que da una contraseña temporal nueva. Historial de la cuenta de solo inserción (migración `seguridad.0003`); la base impide que alguien se desactive a sí mismo.
  - Revisión: 1 importante y 5 menores, corregidas todas:
    - Importante: en Desactivar, un código incorrecto no contaba para el límite de intentos (el error revertía la transacción) y se podían probar códigos sin límite. Ahora el código se comprueba bajo el candado y el intento se guarda aunque sea incorrecto; con prueba de regresión y de mutación.
    - Ya no se gasta un código de respaldo si otro administrador desactivó la cuenta al mismo tiempo.
    - Fechas extremas en los filtros (9999-12-31) daban error 500: ahora se limitan a 2020 y al día más adelantado.
    - Un detalle de bitácora con tipos raros ya no rompe la página.
    - Reactivar no adivina entre cuentas que solo difieren en mayúsculas.
    - Índice por fecha en la bitácora (migración `auditoria.0003`).
  → [[P-018 Propuesta de paneles RH y supervisor]], [[P-016 Alta y contraseña de administradores]]
- **D-134** Contraseña mensual de los reportes: una por mes, generada por el sistema y **guardada en el servidor** "para mayor facilidad" (decisión del usuario, 2026-12-09). Se descarta que el administrador la vuelva a escribir en cada exportación. Se guardará cifrada con una llave que vive fuera de la base (variable de entorno), nunca en texto plano en la base ni en logs. Riesgo aceptado: quien tome el servidor completo (base y llave) puede abrir los reportes. Se implementa en la 9c. Reemplaza la [Propuesta] de la especificación 7 ("no guarda la contraseña"). → [[P-006 Exportación cifrada Excel y PDF]]
- **D-135** Plan de la parte 9 aprobado por el usuario ("continúa con lo demás", 2026-12-09): 9a vista previa, 9b verificación obligatoria, 9c exportación cifrada (librerías `openpyxl`, `msoffcrypto-tool`, `reportlab`, `pypdf`: se revisan antes de instalar), 9d reporte automático y archivo después, cuando la empresa decida el almacenamiento. Una revisión independiente y un commit por subparte. → [[P-006 Exportación cifrada Excel y PDF]], [[P-007 Verificación obligatoria antes de exportar]], [[P-008 Reporte mensual automático]]
- **D-136** Criterios de Claude en la parte 9a (vista previa de reportes; se pueden cambiar):
  - Solo días cerrados en todos los puestos; el periodo en curso se marca incompleto.
  - Cada día va al reporte del lugar donde la persona tenía su puesto ese día (D-106).
  - El reporte anual lleva solo el resumen por persona y por mes, sin el detalle por día (con cientos de personas, el detalle anual serían decenas de miles de renglones). **Revisar con el usuario.**
  - Ubicación en texto = puesto, servicio, ciudad y zona: el puesto no tiene campo de dirección (D-086 la suponía). Agregarla requiere un campo nuevo en Catálogos.
  - La vista previa es una consulta y no va a la bitácora; sí irá la validación y la exportación (9b, 9c).
  - Medido con 300 personas en un servicio: mensual 0.7 s (3.7 MB de página), anual 2.7 s.
  → [[P-006 Exportación cifrada Excel y PDF]], [[P-012 Ubicación en el reporte]]
- **D-137** Revisión independiente de la 9a (2026-12-09): 0 altas, 1 media, 3 bajas y pruebas faltantes; corregidas todas.
  - Media: un día sin calcular, de descanso o de vacaciones decía "Comida: No"; ahora dice "Sin calcular", "Descanso" o "Vacaciones". Solo regreso sin salida a comer se dice tal cual.
  - Quien estuvo en el lugar hace tiempo ya no se calcula, y el cierre del periodo se toma de las zonas de los puestos del lugar (antes, alguien que hoy está en Tijuana retrasaba un día el reporte de un lugar en Cancún cerca de la medianoche).
  - Avisos de fecha distintos ("todavía no llega", "demasiado antigua"); el mínimo del campo sale de la constante.
  - Pruebas nuevas: sin segundo factor, falta quitada, ajuste deshecho, salida del lugar, lugar sin puestos, consultas fijas en semanal y mensual con vacaciones y ajustes. Prueba de mutación del cierre: falla sin el arreglo.
  → [[P-006 Exportación cifrada Excel y PDF]]
- **D-138** Respuestas del usuario a D-136 (2026-12-09):
  - Reporte anual "por mes, o sea de los 12 meses, información general de los doce meses": se agregó una tabla general con los 12 meses (personas, días que debían trabajar, asistencias, faltas, retardos, salidas faltantes, incidencias de comida, vacaciones, sin calcular), con los meses sin días cerrados marcados y el total del año. Se conserva debajo el detalle por persona y por mes (criterio de Claude; confirmar si se quiere quitar).
  - Ubicación: "exacto así". Los lugares se capturan a mano en Catálogos (zona, ciudad, servicio, puesto) y la persona se vincula a un puesto al darla de alta o con "Cambiar de puesto"; eso ya existe desde la 7a y la 7b. Se descarta el campo de dirección del puesto.
  → [[P-006 Exportación cifrada Excel y PDF]], [[P-012 Ubicación en el reporte]]

## 2026-12-10

- **D-139** Verificación antes de exportar (9b), respuestas del usuario (2026-12-10):
  - Las anomalías se marcan como "Revisada" **por persona**: una marca cubre las anomalías que la persona tiene en el periodo; "Corregir" va por día.
  - Una anomalía ya revisada en Incidencias (con comentario) cuenta como revisada.
  - Si el reporte cambia a media verificación (corrección, día nuevo cerrado), se conservan las marcas que siguen valiendo; los 60 s y el recorrido hasta el final empiezan de nuevo.
  → [[P-007 Verificación obligatoria antes de exportar]]
- **D-140** Revisión independiente de la 9b (2026-12-10): 0 altas, 3 medias, 7 bajas; corregidas todas. Criterios de Claude (se pueden cambiar):
  - El recorrido cuenta solo si se vio el inicio del reporte y después su final; al recargar, el navegador no regresa a donde iba.
  - El tiempo y el recorrido se reinician si la página se vuelve a abrir tras 10 minutos sin actividad (reiniciar en cada apertura dejaría sin salida a quien no tiene JavaScript).
  - La huella del contenido es un SHA-256 de un JSON canónico con versión (`v1:`), no del `repr` de Python.
  - "Qué corrigió" cuenta también cambios de datos y bajas; ya no cuenta las revisiones de Incidencias; las correcciones que dicen su día cuentan solo si es del periodo.
  - Una marca vale por anomalía (día y tipo), no por la hora exacta.
  - La base exige recorrido para una verificación confirmada.
  → [[P-007 Verificación obligatoria antes de exportar]]
- **D-141** Ciberseguridad (usuario, 2026-12-10): se guardan 13 de las 818 skills de `mukul975/anthropic-cybersecurity-skills` (las que aplican a una app Django detrás de VPN). La pasada completa se hace al final del proyecto; desde ahora cada parte se construye con buena defensa usando esas skills como lista de verificación. Sus scripts solo se corren contra el servidor local. → [[P-020 Revisión de ciberseguridad]]
- **D-142** Diseño visual (usuario, 2026-12-10): la etapa de diseño visual profesional (colores y partes que se ven mal) va al final, cuando esté toda la lógica del sistema. Se conserva la distribución de la información. → [[P-021 Diseño visual profesional al final]]
- **D-143** Parte 9c, respuestas del usuario (2026-12-10):
  - Librerías autorizadas: XlsxWriter (en lugar de openpyxl, sin versiones desde 2024-06), msoffcrypto-tool, reportlab (con Pillow, D-082) y pypdf con cryptography.
  - La contraseña mensual es la **del mes en que se exporta**: todo lo exportado en diciembre se abre con la de diciembre.
  - **Todo administrador** puede ver la contraseña en Reportes con "Mostrar contraseña"; cada vez queda en la bitácora (sin la contraseña).
  → [[P-006 Exportación cifrada Excel y PDF]]
- **D-144** Requisitos del usuario para la 9c (2026-12-10):
  1. El cifrado de msoffcrypto-tool es experimental según sus autores (solo OOXML): se queda, con prueba automática (cifrar, descifrar con la misma librería y comparar; además confirmar AES-256 en el encabezado y que una contraseña incorrecta no abre). Abrirlo una vez a mano en Excel y en LibreOffice.
  2. El archivo sin cifrar nunca toca el disco: Excel y PDF se generan y cifran en memoria (`io.BytesIO`); en la 9c se envían directo al navegador.
  3. pypdf con `algorithm="AES-256"` explícito (sin él puede quedar RC4) y prueba que lo compruebe con `PdfReader`. La contraseña nunca en el código ni en los logs.
  → [[P-006 Exportación cifrada Excel y PDF]]
- **D-145** Llave perdida a mitad de mes (usuario, 2026-12-10): cada mes tiene la contraseña original y **2 reemplazos**. Para pedir un reemplazo, el administrador escribe **su propia contraseña de entrada** (la que creó al darse de alta), con el mismo límite de intentos que al cambiarla. Si se gastan los 2, **se permite otro con aviso**: queda marcado en la bitácora como fuera del límite. El reemplazo solo se ofrece si la llave del servidor ya no abre la contraseña del mes. El número de reemplazos es configurable (`REPORTES_REEMPLAZOS_MES`). Formato confirmado: 16 caracteres. → [[P-006 Exportación cifrada Excel y PDF]]
