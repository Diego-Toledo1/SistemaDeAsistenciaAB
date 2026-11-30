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
- **D-024** Empresa y Servicio son **dos niveles** del catálogo. Provisional: cambiará cuando la empresa entregue empleados, zonas y catálogos. → [[P-014 Fase 1 estructura y modelo de datos]]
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
- **D-050** Panel del administrador: diseño fluido y limpio, colores principales rojo y negro, filtros y dashboard. Antes de construirlo, Claude presenta el contenido completo para ajustarlo con el usuario. → [[P-005 Dashboard del administrador]]
- **D-051** El administrador puede registrar desde el panel, de forma manual, las horas de un guardia; esos registros aparecen en los reportes, con su zona. Requisito firme del usuario. → [[P-017 Registro manual desde el panel]]
- **D-052** No se registra personal real mientras la aplicación esté en desarrollo. Los datos reales entran cuando el flujo sea correcto y las pruebas correspondientes hayan pasado. → [[Contexto]]
- **D-053** Playwright, solo para desarrollo, para verificar pantallas en navegador. → [[Manual de skills del dashboard]]
- **D-054** Si una checada no se puede confirmar, tras dos "Comprobar" fallidos la pantalla ofrece "Salir sin confirmar", que no afirma que no se registró (complementa D-048). → [[P-015 Fase 2 celular del puesto]]
- **D-055** PWA: todos los celulares son Android; nombre bajo el ícono "Asistencia A&B"; ícono provisional en negro y rojo hasta tener el logo. → [[P-015 Fase 2 celular del puesto]]
- **D-056** Panel del administrador: **antes de escribir código, Claude avisa al usuario y espera sus indicaciones exactas** sobre cómo gestionarlo (refuerza D-050). → [[P-005 Dashboard del administrador]]
