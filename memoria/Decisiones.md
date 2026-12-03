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
- **D-031** Mientras no exista el panel del administrador, los códigos de activación y la revocación de celulares se hacen desde el admin de Django, auditados en la bitácora. → [[P-015 Fase 2 celular del puesto]]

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
