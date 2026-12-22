# Registro de asistencia para personal de A&B Servicios de Seguridad Privada y Limpieza

Documento vivo de especificación. Estado: **borrador v0.26 (2026-12-21)**. Historial de cambios: `memoria/Decisiones.md`.
Marcas: [Decidido], [Pendiente] y [Propuesta] (por confirmar).

> **Importante:** el proyecto está en cambio constante. **Nada es oficial hasta que lo apruebe el jefe de la empresa.** "Decidido" significa acordado para avanzar, no aprobado. El diseño debe permitir cambiar reglas sin rehacer el sistema.

---

## 1. Usuarios

| Rol | Cantidad | Qué hace |
|---|---|---|
| Empleado (guardia / limpieza) | ~500 hoy, +1,000 el próximo año | Registra entrada, comida y salida |
| Administrador | 4 [Decidido] | Dashboard, correcciones, validación y exportación de reportes |

- [Decidido] Sin supervisores: solo administradores (D-061).

## 2. Acceso del empleado

- [Decidido] El celular **es del puesto y se comparte** entre varios empleados.
- [Decidido] Sin PIN por ahora ([Pendiente] se evalúa después). Sin foto.
- [Decidido] El empleado **escribe su nombre completo a mano** y oprime "Continuar". **No se muestran sugerencias ni listas de nombres**, para que no toque por error el nombre de otra persona. (Puede cambiar después.)
- [Propuesta] Reglas para reconocer el nombre escrito:
  - No importan mayúsculas, acentos, espacios de más ni el orden de las palabras ("perez lopez juan" = "Juan Pérez López").
  - Si no coincide con nadie: mensaje grande "No encontramos ese nombre, revísalo" y **no se registra nada**.
  - Si coincide: pantalla con **su nombre en grande** y el botón que le toca.
  - [Decidido] Homónimos (dos empleados con el mismo nombre completo), provisional (D-029): se desempata con el puesto del celular; si siguen empatados, mensaje "Pide ayuda al administrador" y no se registra nada.
- [Decidido] Un empleado puede checar en el celular de **otro puesto** (D-028): se registra con el puesto donde checó y queda la incidencia "checó fuera de su puesto".
- [Decidido] Si el nombre lo tienen dos o más empleados activos, la pantalla muestra también su puesto y servicio (D-045).
- [Decidido] Límite de nombres no encontrados por celular: 20 en 10 min lo bloquean 2 min (D-043, configurable). No se guarda lo escrito.
- [Decidido] Entre "Continuar" y el botón hay 2 min (configurable); después se vuelve a escribir el nombre.
- [Decidido] **Sin conexión no se registra** (D-030): mensaje grande "Sin conexión, no se registró, intenta otra vez". Si la señal se corta después de enviar, dice "No pudimos confirmar tu registro" y permite comprobarlo sin duplicar (D-048). Tras dos comprobaciones fallidas ofrece "Salir sin confirmar" (D-054).
- [Decidido] Apariencia (D-049): negro y rojo, título "Registro de asistencia y salida - Servicios de Seguridad Privada y Limpieza", hora con a.m. y p.m.
- [Decidido, parte 6a del panel] Título según la empresa (D-078, D-080): mientras la pantalla muestra a una persona identificada (botón, confirmación, "Ya registraste", "Jornada terminada", sin conexión o sin confirmar), el subtítulo es "<empresa de la persona> - Servicios de Seguridad Privada y Limpieza", con el nombre de la empresa del catálogo. Antes de escribir el nombre y en los avisos que no muestran a la persona, el título es neutro.
- [Decidido] La búsqueda con sugerencias (filtro mientras escribes) es **solo para el panel administrativo**.
- [Decidido] La app se instala como ícono en Android (PWA), con el nombre "Asistencia A&B" y un ícono provisional, y abre directo (D-055). Si se abre sin señal muestra una página "Sin conexión", y si el servidor falla, "El sistema no está disponible"; el celular no guarda nombres ni checadas.
- La hora de cada registro la pone **el servidor**, nunca el celular.

## 3. Jornada y botones

- [Decidido] Jornada de **8 horas en total**, un solo tipo de turno.
- [Decidido] La hora de comida va **dentro** de las 8 h (8 h de presencia = 7 h de trabajo + 1 h de comida).

El empleado ve **un solo botón grande** que cambia según lo que toca:

```
[SIN ENTRADA] --ENTRADA--> [TRABAJANDO] --SALIR A COMER--> [EN COMIDA]
     --REGRESAR DE COMER--> [TRABAJANDO] --SALIDA--> [JORNADA TERMINADA]
```

- [Decidido] Desde TRABAJANDO solo aparece "Salir a comer"; la **salida se marca después de regresar de comer** (D-025). El servidor rechaza cualquier checada que no sea la que toca.
- [Decidido] Entre dos checadas de la misma persona deben pasar **5 minutos** (D-044, configurable); mientras tanto se muestra su última checada en lugar del botón.
- [Decidido] Solo **turnos de día**: un horario no puede cruzar la medianoche (D-026).

Después de cada registro: confirmación grande con hora, sonido y vibración. Luego la pantalla vuelve a la búsqueda de nombre para el siguiente empleado.

### 3.1 Hora de comida (1 h obligatoria)

- [Decidido] **Regla B, registro + incidencia:** el empleado marca "Salir a comer" y "Regresar de comer", y puede regresar cuando quiera, después del tiempo mínimo entre checadas (D-044). Queda como **incidencia** en el reporte si comió **menos de 60 min**, **más de 60 min** o si **no marcó comida** en el día.
- Las incidencias de comida aparecen en la lista de anomalías de la verificación antes de exportar (7.1).
- [Decidido] **Sin tolerancia** en la comida: 59 o 61 min ya son incidencia. Configurable, con valor 0.
- La regla es configurable; A (bloqueo hasta los 60 min) y C (descuento automático de 1 h) quedan como alternativas.

## 4. Faltas y retardos [Decidido]

Cada empleado tiene un **horario asignado** (hora de entrada y días de trabajo).

- [Decidido] **Tolerancia: 15 minutos.**
- [Decidido] **Descanso: solo domingo.** Días laborales: lunes a sábado.
- **Retardo:** entrada más de 15 minutos después de la hora asignada (entrada 07:00 → 07:15 a tiempo, 07:16 retardo).
- [Decidido] Los minutos se cuentan como se ven en el reloj, sin segundos: 07:15:59 es a tiempo; una comida de 12:00 a 13:00 son 60 min aunque haya segundos de diferencia (D-027).
- [Propuesta] El día de la baja todavía cuenta como día del empleado; desde el día siguiente ya no genera faltas.
- **Falta:** día laboral (lunes a sábado) sin entrada registrada al cierre del día.
- **Salida faltante:** entrada sin salida al cierre → incidencia para revisión.
- [Decidido, parte 7c] **Falta marcada y falta quitada (P-019, D-116, D-121):** un administrador puede marcar falta en un día de trabajo (laboral, dentro del periodo de la persona, sin vacaciones, hoy o antes), aunque tenga checadas: el día queda solo como falta (sin retardo, comida ni otras incidencias) y las checadas se conservan. También puede quitar la falta que calculó el sistema en un día cerrado: el día deja de ser falta y sale del porcentaje de asistencia (no hay "falta justificada"). Las dos se deshacen ("volver a lo que dice el sistema"). Todo pide motivo y vale la última decisión del día. Si después el día deja de admitirla (vacaciones, baja, ya registró su entrada), manda lo que calcula el sistema y la decisión solo se puede deshacer.
- [Pendiente] ¿Cuántos retardos equivalen a una falta, si aplica?
- [Pendiente] Días festivos oficiales: ¿se trabajan o cuentan como descanso? Mientras tanto, los festivos que se capturan en las reglas cuentan como descanso (D-130); si se decide que se trabajan, basta con quitarlos de la lista.
- [Decidido] El administrador registra las vacaciones (primer y último día) y esos días no cuentan como falta (D-072). Si alguien checa en vacaciones, se registra y queda como incidencia (D-081). No se capturan incapacidades ni permisos (D-064). El registro y la cancelación están construidos, sin pantalla; cambian el cálculo según 4.1. Para mover la fecha de ingreso o de baja, antes hay que cancelar las vacaciones que queden fuera.
- [Decidido, parte Reglas del panel] Tolerancia, días laborales, comida, tiempo entre checadas, dudas por día y festivos son **configurables** desde el panel (sección Reglas, ver 5).

### 4.1 Cálculo del día [Decidido, parte 2 del panel]

- El día, su cierre y la hora de entrada esperada se cuentan en la zona horaria del puesto del empleado; cada checada se lee en la zona del celular donde se registró (D-046). Una entrada en otro huso se mide como la vio la persona.
- Se aplican las correcciones sin tocar el original: ajustar cambia la hora, anular quita, agregar pone una checada (registro manual). Si en un día quedan dos del mismo tipo y una es agregada, vale la más reciente (contando la hora en que se registró, ajustó o agregó) y el día se marca "checada sustituida". Si las dos son originales, el día sale con error para que el administrador lo resuelva.
- Vacaciones: sin falta ni retardo; si checa, incidencia "checó en vacaciones" (D-072, D-081).
- Datos raros no detienen el cálculo: una secuencia con huecos o horas desordenadas (reloj atrasado) se marcan como anomalía para revisión.
- Estado del momento, uno por persona: por llegar, sin entrada, presente, en comida, terminó, falta, salida faltante, descanso, vacaciones.
- Porcentaje de asistencia: quienes checaron entrada entre quienes ya debían llegar (hora de entrada más tolerancia, o día cerrado); no cuentan descansos ni vacaciones.
- Una persona sin entrada es falta aunque tenga otras checadas; checadas antes del alta o después de la baja no son falta ni retardo, solo anomalía.
- Si alguien checa en un huso más al oeste que su puesto, su día cierra a la medianoche de su puesto: puede verse "salida faltante" unas horas antes de que marque su salida.
- Cualquier caso marcado se corrige desde el panel con una corrección auditada (D-088).
- Solo turnos de día (D-026, D-087). La zona del día es la del puesto actual del empleado: si cambia de puesto a otro huso, sus días anteriores se recalculan con el nuevo.

## 5. Organización

[Decidido] Jerarquía (los catálogos los proporciona la empresa después [Pendiente]):

```
Empresa (A&B, Shalom, Zabdi) ─┐
Zona → Ciudad → Servicio → Puesto → Empleado
```

- Cada celular queda vinculado a un **puesto**.
- [Decidido] Zona, provisional (D-057): por lo regular zona, ciudad y servicio (zona Morelos, ciudad Cuernavaca, servicio INEGI). [Pendiente] Datos reales de la empresa; mientras, datos de prueba.
- [Decidido] El sistema atiende a **tres empresas**: A&B, Shalom y Zabdi. La empresa pertenece a la persona: en un mismo lugar puede haber personal de dos (D-078). Zona y ciudad sustituyen a Estado y a la empresa cliente (D-075). El puesto conserva su zona horaria.
- Datos del empleado: nombre completo, tipo (guardia / limpieza), puesto, horario, fecha de alta, fecha de baja. [Decidido] Además empresa, teléfono (número personal, por confirmar), fecha de nacimiento y género; la foto está sin construir. Con aviso de privacidad (D-071, D-077) y ningún documento personal (D-066). Activo = sin baja o con baja posterior a la fecha consultada.
- Los cambios de horario y de reglas se guardan con fecha de vigencia: no recalculan los días anteriores.

## 6. Dashboard del administrador

- Lista de **todos** los guardias y del personal de limpieza.
- Filtros: nombre, zona, día, mes (y empresa, ciudad, servicio y puesto).
- [Decidido por el usuario, D-161] **Selector de empresa** en la barra de arriba de todo el panel: una de las tres empresas o "Todas las empresas" (al entrar). Se guarda en la sesión de cada administrador y filtra Inicio, Resúmenes, Empleados, Asistencia, Incidencias, Mensajes y la cuenta de mensajes del menú; en Reportes viene preseleccionada. Sustituye el filtro "Empresa" de cada pantalla. No filtra Catálogos, Horarios, Celulares, Reglas, Bitácora ni Administradores. Solo empresas activas; no va a la bitácora. Detalle: `docs/Guia del sistema.md`, 1.1.
- [Decidido por el usuario, D-162] Diseño visual (P-021): barra lateral azul (#1e2b4a) con el sello "A&B", base blanca y gris con modo claro y oscuro, colores de estado apagados, cajas sin sombra. La distribución no cambia.
- [Decidido] Los 4 administradores pueden hacer todo. Todas sus acciones quedan en la bitácora (quién, qué y cuándo), con filtros (D-058).
- [Decidido] Se usa en computadora, tableta y celular (D-060).
- [Decidido, parte 3 del panel] El panel está en `/panel/` y usa el mismo acceso que el admin de Django: usuario, contraseña, segundo factor y contraseña propia tras la temporal. A quien no es administrador (o no ha puesto su contraseña) el panel le responde "no encontrado", sin revelar la ruta del admin (D-089). Un administrador que ya puso su contraseña y le falta el segundo factor o cambiar la temporal pasa por ese paso y, al entrar con el código de la app, regresa a la página del panel que había pedido (solo rutas del panel). Si entra con un código de respaldo sigue a configurar la app y no regresa al panel. Las secciones que aún no existen aparecen en el menú como "Próximamente", sin enlace. Modo automático, claro u oscuro, guardado en el navegador.
- Indicadores del día: presentes, en comida, retardos, faltas, salidas faltantes.
- [Decidido] Diseño fluido y limpio, blanco y grises suaves, modo claro y oscuro (D-050, D-069). Las pantallas del empleado siguen en negro y rojo (D-049).
- [Decidido] Tablero general y panel del empleado, con su información e historial (D-061).
- [Decidido, parte 4 del panel] Pantallas de consulta, sin cambiar datos:
  - **Inicio:** personal en este momento por estado, porcentaje de asistencia de quienes ya debían llegar, retardos de hoy; atención inmediata (sin entrada, sin salida el último día laboral, fuera de su puesto, días que no se pudieron calcular); faltas y retardos de los últimos 14 días laborales; asistencia de hoy por zona; servicios con más faltas e incidencias de los últimos 6 días laborales. Cada número de hoy y de cada día lleva a Asistencia ya filtrada; los de varios días (servicios con más faltas, incidencias de la semana) llevan a Incidencias con esos días y ese filtro (D-099). Incidencias cuenta todos los días del periodo; el Inicio, solo los días laborales, así que en un día no laboral con checadas los números pueden diferir. Las gráficas de días anteriores solo incluyen días que ya cerraron en el puesto de todos.
  - **Empleados:** lista con filtros por nombre (sin acentos ni orden de palabras), tipo, empresa, zona, ciudad y servicio, con su horario y su estado de hoy.
  - **Panel del empleado:** datos, resumen del mes, vacaciones, calendario del mes e historial de checadas; las horas corregidas se marcan.
  - [Decidido, parte 5a] **Vacaciones desde el panel del empleado:** registrar (primer y último día) y cancelar, con confirmación; la cancelación no borra el registro y ambas van a la bitácora.
  - [Decidido, parte 5a] **Corregir una checada del celular** (D-088, D-095): ajustar su hora o anularla, con motivo obligatorio (al menos una palabra) y un paso de confirmación. La original no cambia; la corrección guarda autor y fecha, y va a la bitácora sin el motivo. La hora nueva se lee en la zona y el día en que se registró la checada; no puede ser futura ni romper el orden del día. Solo se anula la última checada de la secuencia vigente. Anular no se deshace: si fue un error, la hora se repone con un registro manual (parte 5b). Cada checada muestra su zona horaria; una hora que el cambio de horario salta o repite se rechaza. Al guardar se comprueba que el día siga como se confirmó (evita doble envío y cambios de otro administrador en medio). En un día desordenado se acepta un ajuste que reduce el desorden (D-096).
  - **Asistencia:** un día (hoy en cada puesto, o una fecha elegida, que se muestra tal cual y puede llegar hasta el día más adelantado entre las zonas) con la jornada de cada persona, filtros por estado e incidencia, y comparación con el mismo día de la semana anterior. [Decidido, parte 7c] Es también la sección para **registrar asistencia** (P-019, D-121): columna "Qué dice el sistema" ("Nunca registró su entrada", "Entrada tardía por 25 min", "No ha registrado su entrada: debía llegar a las 7:00 a.m. (hace 2 h)", "Falta marcada por un administrador", etc.), filtro "Sin registrar" (sin entrada, falta o salida faltante) y, por persona, Registro manual (con la persona y el día ya puestos), Marcar falta, Quitar falta o Deshacer ajuste de falta, según el día (4). Los mismos botones salen por día en el historial de la persona. Marcar, quitar o deshacer abre una página con cómo está el día y el último ajuste, pide el motivo (al menos una palabra de 3 letras, a lo más 200 caracteres) y regresa a la lista con sus filtros. Al guardar se comprueba que el último ajuste del día siga siendo el que se vio (otro administrador en medio), aunque falte el motivo; un doble envío del mismo administrador en 2 minutos guarda una sola vez. Si el día ya tiene un ajuste, para cambiarlo primero se deshace. El registro manual avisa, al confirmar y al guardar, que no quita una falta marcada. Se guarda en el historial de la persona (solo inserción) con autor y la hora del servidor, sale en "Cambios recientes" y va a la bitácora sin el motivo. Una falta marcada hoy aparece como "Falta" en "Personal en este momento".
  - "Hoy" es el día de cada puesto en su zona horaria; cada hora se muestra en la zona en que se registró. Un día sin horario o sin reglas aparece como "No se pudo calcular".
  - Nota de zona horaria (D-090): Inicio, Asistencia y el historial del empleado (y toda consulta de días anteriores) llevan una nota que explica que cada día se cuenta en la hora local de su puesto y cierra a su medianoche, y que la fecha de arriba es la del centro del país.
- [Decidido] Mensajes de duda o asistencia enviados desde el celular después de la entrada (D-063). Se aclaran llamando desde el número de la empresa (D-073).
- [Decidido, parte 6c del panel] **Mensajes (D-101):** lista de las dudas con nombre (enlace a su panel), texto, fecha y hora del puesto desde donde se envió, servicio y puesto, teléfono personal (enlace para llamar) y empresa. Primero las sin atender y, dentro de cada grupo, de la más reciente a la más vieja por fecha de envío; sin periodo por omisión, para que ninguna sin atender se esconda. Filtros: estado (sin atender o atendido), periodo, nombre, tipo, empresa, zona, ciudad y servicio (como en Incidencias, zona, ciudad y servicio son los del puesto actual de la persona, no los del puesto desde donde envió la duda); las cuentas de sin atender y atendidos respetan los filtros salvo el de estado. "Marcar atendido" abre una pantalla con la duda y el teléfono, y pide qué se resolvió (obligatorio, al menos una palabra con letras, hasta 200 caracteres; como todos los textos del panel, se le quitan los caracteres invisibles y de control); regresa a la lista con los mismos filtros. Se guarda aparte, de solo inserción, uno por mensaje, con autor y fecha; no se deshace y no cambia ningún registro. Va a la bitácora sin el texto ni el comentario. Un doble envío u otro administrador a la vez: "Ese mensaje ya estaba atendido." El menú muestra cuántos hay sin atender y el Inicio los pone primero en "Atención inmediata", con enlace a la lista filtrada.
- [Decidido, parte 7a del panel] **Catálogos (D-105, D-109):** empresas y lugares (zona, ciudad, servicio y puesto) en una pantalla: empresas con sus personas activas; lugares en árbol por zona, con zona horaria, personas activas y celulares de cada puesto. Filtro por zona y "también lo inactivo" (por omisión solo lo activo). Se puede agregar, cambiar el nombre y desactivar o reactivar; nada se borra y todo va a la bitácora (el cambio de nombre, con el antes y el después). Reglas: el nombre lleva al menos una letra, sin caracteres invisibles, y no se repite dentro del mismo lugar sin distinguir mayúsculas ni acentos; nada se mueve de lugar; la zona horaria del puesto es obligatoria, de la lista de México, y ya no cambia cuando el puesto tiene personas asignadas, checadas, registros manuales o dudas (los días de su gente se calculan con ella); un lugar no se desactiva con lugares activos dentro, ni se reactiva dentro de uno inactivo, ni se agrega dentro de uno inactivo. Desactivar muestra antes sus efectos: un puesto inactivo deja sin checar a sus celulares (se reanudan al reactivarlo) y dice cuántas personas siguen asignadas; una empresa inactiva solo deja de ofrecerse para altas nuevas, y su gente sigue checando. Un doble envío guarda una sola vez.
- [Decidido, parte 7b1 del panel] **Alta y datos del personal (D-105, D-111, D-114, D-117):** "Dar de alta" en Empleados pide nombre completo, tipo, empresa y puesto activos, horario (de la lista; "sin horario por ahora" deja sus días sin calcular), fecha de ingreso (a lo más 60 días adelante), y opcionales teléfono (10 dígitos), nacimiento (antes del ingreso) y género. El nombre completo es con el que la persona checa: al menos nombre y un apellido, solo con letras, y no se repite con otra persona activa (sin distinguir mayúsculas ni acentos). "Editar datos" en el panel del empleado cambia nombre, tipo, teléfono, nacimiento y género; la empresa no (un cambio de empresa es baja y alta nueva, D-086); la fecha de ingreso se corrige aparte (ver abajo, D-155). Los errores se muestran todos a la vez, junto a su campo. Cada alta y cambio queda en el historial de la persona y en la bitácora, sin datos personales (solo qué campos cambiaron). Un doble envío guarda una sola alta.
- [Decidido, propuesta en revisión] **Corregir la fecha de ingreso (D-155):** en el panel del empleado, "Corregir fecha de ingreso" pide la fecha correcta y un motivo; primero muestra qué cambia y después se confirma. Hacia atrás, agrega al historial el puesto y el horario con que entró desde la fecha nueva (no edita los anteriores) y esos días cuentan como "Asistencia por corrección de ingreso" (D-157): si debía trabajarlos y no tienen checadas, asistencia completa según su horario, con comida normal y sin incidencias; con checadas, se calculan con ellas; descansos y vacaciones no cambian; una falta marcada después vale como falta. No se crean checadas: el reporte dice "Según horario" y lo explica en observaciones. Sin horario al ingresar, quedan "sin calcular". El movimiento guarda la fecha anterior, y de él salen esos días. Hacia adelante, no se permite si antes de la fecha nueva hay checadas o registros manuales, vacaciones, faltas marcadas o quitadas, o cambios de puesto u horario. Misma regla de fechas que el alta (desde 2020, a lo más 60 días adelante, después del nacimiento) y no después de la baja. Si otro administrador la cambió mientras se revisaba, no se guarda. Queda en el historial de la persona, en "Cambios recientes" y en la bitácora (fechas anterior y nueva, sin el motivo). Un doble envío guarda una sola corrección. Detalle en `docs/Guia del sistema.md`, sección 3.4.
- [Decidido por el usuario, D-147 y D-150] **Importar empleados desde Excel (P-022):** en Empleados, "Importar desde Excel" (también desde "Dar de alta").
  - "Descargar plantilla" baja el Excel vacío, sin contraseña: columnas correctas, listas para elegir (tipo, género, zona horaria y empresas activas), hoja «Lugares» con zonas, ciudades, servicios y puestos activos e instrucciones. Solo catálogos, ningún dato de personas.
  - Al subirlo, el sistema lo **analiza sin guardar nada**: errores por renglón de Excel y columna (mismas reglas que el alta de uno por uno, más nombre repetido dentro del archivo), lo que se va a registrar y lo que se crearía.
  - Zonas, ciudades, servicios y puestos que no existen se crean, avisando; un puesto nuevo pide su zona horaria. Con hora de entrada y salida se usa el horario activo con esas horas o se crea uno ("07:00 a 15:00"), avisando; sin horas queda sin horario. Las empresas deben existir. Lo inactivo no se reutiliza: se pide reactivarlo.
  - Solo con el análisis limpio aparece "Registrar N personas". Se guarda todo o nada; si algo cambió desde el análisis (otra alta, otro lugar), no se guarda y se muestra el análisis nuevo. El análisis vale una hora y solo para quien lo hizo. Un doble envío registra una vez.
  - Bitácora: cada alta, lugar y horario como siempre, más "Importó empleados desde Excel" con cuántos (sin nombres).
  - Topes: 2 MB, 1000 personas por archivo, sin macros; el archivo se lee en memoria y no se guarda en el servidor.
- [Decidido, parte 7b1] **Historial de puesto (D-106):** cada persona tiene su puesto desde una fecha; cada día se calcula en la zona horaria del puesto que tenía ese día. Al migrar, cada persona existente empieza su historial con su puesto actual desde su ingreso.
- [Decidido, parte 7b2 del panel] **Baja, deshacer baja y cambio de puesto (D-106, D-112, D-113, D-119):** en el panel del empleado. "Dar de baja" pide el último día de trabajo (desde el ingreso y a lo más 60 días adelante) y un motivo; desde el día siguiente el celular ya no la reconoce. No se acepta si tiene checadas vigentes después de esa fecha (hay que anularlas antes), vacaciones después o un cambio de puesto después. "Deshacer baja" pide motivo y la vuelve activa, siempre que nadie activo tenga ya su nombre completo; para cambiar la fecha de una baja se deshace y se da de nuevo. "Cambiar de puesto" pide el puesto activo nuevo, la fecha desde (hoy o pasada en todas las zonas de México, no antes del ingreso ni después de la baja; con una baja futura todavía se puede) y un motivo; desde esa fecha sus días se calculan en la hora del puesto nuevo, y las checadas ya hechas conservan su puesto. Un cambio con fecha anterior a otro ya guardado vale solo hasta ese otro, y el aviso lo dice. Un registro manual se marca fuera de puesto según el puesto que tenía ese día. Todo queda en el historial de la persona ("Movimientos", con autor, fecha y motivo) y en la bitácora. Un doble envío guarda una sola vez.
- [Decidido, parte de Horarios del panel] **Horarios (D-124, D-125):** sección "Horarios" del menú. Lista de horarios activos (y, si se pide, los inactivos) con entrada y salida, duración y cuántas personas activas lo tienen hoy; gráfica de personal por hora de entrada; aviso de cuántas personas activas no tienen horario hoy, con enlace a Asistencia. Un horario se agrega con nombre (al menos una letra, sin repetirse aunque cambien mayúsculas o acentos), hora de entrada y de salida (solo turnos de día, al menos una hora). Nunca se borra: se desactiva (deja de ofrecerse en el alta y al cambiar horario; quien lo tiene lo conserva) y se puede reactivar. Sus horas solo se cambian si nunca se asignó; si ya se asignó solo se renombra, y para otras horas se crea un horario nuevo. Cada cambio va a la bitácora.
- [Decidido, parte de Horarios] **Horario de cada persona (D-124, D-125):** historial de solo inserción, como el de puesto. "Cambiar horario" (o "Asignar horario" si no tiene) en el panel del empleado, y "Asignar horario" en Asistencia y en su historial donde un día sale "No se pudo calcular" por falta de horario (con ese día ya puesto como fecha "desde"). Pide horario activo, fecha "desde" (desde su ingreso y hasta 60 días adelante en la zona de su puesto, sin pasar de su baja) y motivo. Desde esa fecha sus días se calculan con el horario nuevo; los anteriores no cambian. En la misma fecha vale el último guardado. Queda en su historial ("Cambio de horario"), en "Cambios recientes" y en la bitácora sin el motivo. Un doble envío guarda un solo cambio.
- [Decidido, parte Reglas del panel] **Reglas (D-108, D-130):** sección "Reglas" del menú con las reglas vigentes hoy, los cambios programados y el historial de versiones (quién, cuándo y motivo; una versión corregida aparece como "Reemplazada"). "Cambiar reglas" parte de los valores vigentes y guarda una **versión nueva** que vale desde la fecha elegida: hoy (el día más adelantado entre las zonas de México) y a lo más un año adelante; los días anteriores no se recalculan. Campos: tolerancia de entrada (0 a 120 min), días laborales (al menos uno), duración de la comida (1 a 240) y su tolerancia (menor que la duración), tiempo mínimo entre checadas (0 a 60), dudas por día (0 a 20) y días festivos (lista de fechas, hasta 60; se desmarcan los que ya no van y se agregan nuevos). Antes de guardar se muestra qué cambia (antes y después) y desde cuándo, con motivo obligatorio; si no cambia nada no se guarda. Si ya hay otra versión programada después, la confirmación avisa que el cambio vale solo hasta el día anterior a esa (que no cambia). Nada se borra: una versión equivocada se corrige guardando otra con la misma fecha y vale la última. Si otro administrador guardó reglas que valen ese día o después mientras se revisaba, se pide revisar otra vez; un doble envío guarda una sola vez. Cada versión va a la bitácora (sin el motivo).
- [Decidido, parte Bitácora del panel] **Bitácora (D-058, D-132):** sección "Bitácora" del menú, solo lectura. Lista de lo que hicieron los administradores (y lo que hizo el sistema o un comando en el servidor), la más reciente primero y paginada, con la hora del centro de México. Filtros: periodo (por omisión los últimos 7 días; fechas al revés se intercambian), administrador (o "Sistema y servidor") y tipo de acción (Personal, Asistencia, Horarios, Catálogos, Celulares, Reglas, Accesos y seguridad, Otros). Cada renglón dice en español qué se hizo y a quién o a qué, con enlace a su pantalla (persona, horarios, catálogos, celulares del puesto, reglas o administradores); el nombre se busca al mostrarla, porque la bitácora no guarda datos personales ni motivos.
- [Decidido, parte Administradores del panel] **Administradores (D-107, D-132):** sección "Administradores" del menú con cada cuenta: activa o desactivada (con quién, cuándo y por qué), último acceso, si tiene la app de códigos, códigos de respaldo sin usar, contraseña temporal pendiente y enlace a sus acciones en la bitácora. "Desactivar" pide motivo y el código de la app de quien lo hace (o uno de respaldo, que se gasta); no se puede desactivar la propia cuenta ni dejar el sistema sin administradores activos. La cuenta desactivada deja de entrar en ese momento, también en sesiones ya abiertas. Crear una cuenta, darle una contraseña temporal nueva y reactivarla siguen por comando en el servidor; reactivar pide motivo y da una contraseña temporal nueva (la anterior ya no sirve). Desactivar y reactivar quedan en el historial de la cuenta (solo inserción) y en la bitácora sin el motivo.
- [Decidido, parte Celulares del panel] **Celulares (D-076, D-127, D-128):** sección "Celulares" del menú; el admin de Django ya no muestra celulares ni códigos (solo sirve para entrar).
  - Lista de celulares con su puesto (zona, ciudad, servicio y puesto), estado (activo, suspendido, revocado o puesto inactivo), fecha de activación y última checada, todo en la hora del puesto. "Activos" son los que pueden registrar (no cuenta los de puestos inactivos). Filtros por estado (por omisión, los que están en uso) y zona; desde Catálogos, el número de celulares de un puesto abre la lista de ese puesto.
  - "Generar código de activación": se elige un puesto activo y el código se muestra una sola vez, en dos grupos de cuatro, con su hora de vencimiento. No se guarda (solo su huella) ni va a la bitácora. Cada código sirve para un celular: para varios del mismo puesto se genera uno por celular.
  - Suspender y reactivar piden motivo. Un celular suspendido muestra "Este celular está suspendido. Pide ayuda a tu supervisor.", sin botones, y no registra checadas ni dudas; al reactivarlo vuelve solo (la pantalla lo comprueba cada 30 segundos), sin código nuevo. Si se suspende a media checada, la checada se rechaza; un reintento de algo que ya se había registrado antes de suspenderlo sí se confirma. Un celular que estaba en "Sin conexión" pasa solo al aviso cuando vuelve la señal.
  - Revocar pide motivo y es para siempre (robo o pérdida); para volver a usar el aparato se activa con un código nuevo. Un celular no cambia de puesto: se revoca y se activa otro.
  - Antes de suspender o revocar se avisa si el puesto se queda sin celular activo. Cada acción queda en el historial del celular (solo inserción, con autor y motivo) y en la bitácora sin el motivo. Un doble envío guarda una sola acción.
- [Decidido, parte 7b2] **Cambios recientes (D-113, D-115):** recuadro en el Inicio con las altas, bajas, bajas deshechas y cambios de puesto u horario de los últimos 7 días (los 12 más recientes), con quién y cuándo. Las faltas marcadas o quitadas y los ajustes deshechos van en una lista aparte del mismo recuadro, con el día al que se refieren y su propio límite de 12, para que no escondan altas ni bajas (parte 7c).
- [Decidido, parte 6b del panel] **Botón "Tengo una duda" en el celular (D-101):**
  - Aparece solo si la persona tiene entrada ese día (del celular o registro manual vigente) y todavía no su salida: en la pantalla del botón (comida, regreso o salida) y en "Ya registraste". No aparece antes de la entrada ni en "Jornada terminada". El servidor lo vuelve a comprobar al recibirla.
  - Pantalla: nombre de la persona, "Escribe tu duda" (hasta 300 caracteres), "No enviar" y "Enviar duda". Hay 10 minutos para escribirla (`CELULAR_DUDA_SEGUNDOS`, 60 a 3600), contados desde que se abre; la cuenta regresiva solo se muestra el último minuto (el lector de pantalla lo anuncia una vez) y al vencer regresa al inicio sin enviar. Cerca del límite de caracteres aparece "Te quedan N letras". Para esto el servidor da, al identificar, una ficha aparte que no sirve para checar (y la de checar no sirve para la duda), válida por ese plazo más el de la pantalla del nombre.
  - Al enviar: "Tu duda se envió. Te llamarán del número de la empresa. Tu registro no cambió."
  - Límite por persona y día: configurable en las reglas (`dudas_por_dia`, 0 a 20; inicial 3; con 0 el botón no aparece). Al llegar al límite: "Ya enviaste 3 dudas hoy. Espera la llamada de la empresa." Si no hay reglas válidas, no se reciben dudas.
  - El texto se limpia (espacios y saltos se juntan; se quitan caracteres invisibles y de control) y debe tener al menos una palabra de 3 letras seguidas, como el motivo de una corrección (D-098). Los números que no son dígitos ("①②③", "ⅠⅡⅢ") no cuentan como letras, tampoco en motivos, comentarios y ubicaciones (D-103).
  - Se rechaza: sin entrada o con salida, cambio de día del puesto mientras se escribía, persona dada de baja, celular revocado o puesto inactivo, ficha vencida, alterada o de otro celular. Cada envío lleva su número de solicitud: repetirlo (doble toque, señal cortada) no crea otro mensaje ni gasta del límite; con otro texto se rechaza. Si se corta la señal, "Comprobar" reintenta el mismo envío; tras dos comprobaciones fallidas ofrece salir (como al checar, D-054). Los avisos de sin conexión, sin respuesta y falla del sistema conservan lo escrito y duran lo que le queda al plazo (al menos 30 segundos).
  - Se guarda aparte, de solo inserción: persona, celular, puesto y su zona horaria, hora del servidor, día local y texto. No cambia ningún registro. El texto no va a los logs.
- [Decidido, parte 5b] **Registro manual (D-051, D-067, D-097):** el administrador registra desde el panel una hora que no se checó (menú "Registro manual", botón en el Inicio y en el panel del empleado, y por día en su historial). Pide empleado (se escribe el nombre y se elige de la lista; la lista muestra servicio, puesto y número para distinguir homónimos), fecha, tipo, hora, puesto (por omisión el suyo) y ubicación en texto (por omisión puesto, servicio y ciudad; la dirección del puesto llega en la parte 7) y motivo. Antes de guardar muestra los datos de la persona y lo que se va a guardar. La hora se lee en la zona del puesto elegido; si no es su puesto, queda como fuera de su puesto. Se rechaza: fecha fuera de su periodo laboral, puesto inactivo, hora futura o que el cambio de horario salta o repite, un tipo que ya existe ese día (se corrige desde su historial), saltarse pasos de la secuencia ("Antes falta registrar: ...") y romper el orden del día. En vacaciones se permite con aviso (D-081). Se guarda aparte de las checadas, con autor, motivo, puesto, zona, fuera de puesto y ubicación; va a la bitácora sin motivo ni ubicación. Al guardar se comprueba que el día siga como se confirmó. Un registro manual se ajusta o se anula desde "Corregir" igual que una checada del celular (D-088). El celular cuenta los registros manuales vigentes del día: si el administrador registró la entrada, el celular ofrece lo que sigue; si lo anula, la vuelve a ofrecer (D-098). Si un día queda con dos del mismo tipo, se marcan y se puede anular cualquiera de las dos aunque haya posteriores. Si se envía dos veces el mismo registro, avisa que ya estaba guardado. El botón por día solo aparece en días hasta hoy dentro de su periodo laboral. El motivo (de registros y correcciones) y la ubicación deben tener al menos una palabra con letras: los números solos no se aceptan (D-098).
- [Decidido, parte 5c] **Incidencias (D-094, D-099):** lista de las incidencias que calcula el sistema en un periodo (por omisión los últimos 7 días hasta hoy; a lo más 31), con filtros por nombre, fechas, incidencia, revisión (pendiente o revisada), tipo, empresa, zona, ciudad y servicio. Cada una se marca "Revisada" con un comentario obligatorio (al menos una palabra con letras, hasta 200 caracteres). La revisión se guarda aparte, de solo inserción, una por persona, día e incidencia, con autor y fecha; va a la bitácora sin el comentario. Revisar no cambia ninguna checada ni el cálculo. Si la incidencia ya no aparece (se corrigió el día), no se puede marcar. Una revisión hecha se conserva aunque después cambie el día. Desde la revisión se puede ir a corregir las checadas del día. Las cuentas de pendientes y revisadas respetan los filtros (salvo el de revisión, que las divide). Si solo se elige "desde", el periodo corre hacia adelante. La lista incluye también a quien checó en el periodo fuera de su periodo laboral. El Inicio muestra "Incidencias por revisar" de los últimos 7 días, contadas igual que la lista, con enlace a las pendientes (diseño aprobado). Los días que no se pudieron calcular no son incidencias: se ven en Asistencia y en "Atención inmediata".
- Correcciones: **nunca se borra el registro original**; la corrección se guarda aparte con autor, fecha y motivo.

## 7. Reportes

- [Decidido] Formatos: **Excel (.xlsx)** y **PDF**, cifrados con **AES-256** (cifrado nativo de Office y de PDF; se abren con contraseña en Excel/Acrobat).
- [Decidido] Cada reporte es de **una sola empresa**, con su logo (D-079).
- [Decidido] Un archivo **por zona, por ciudad y por servicio**: diario, semanal, mensual y anual (D-068). Por guardia: entrada, salida, comida sí o no y hora, incidencias con casilla sí o no.
- [Decidido] La bitácora de administradores no aparece en los reportes de asistencia (D-058). Los reportes se construyen después de la primera etapa del panel (D-059).
- [Decidido, D-146] ~~Reporte mensual automático~~: el sistema no genera ni guarda reportes. El mensual y el semanal son **solo visuales** en el panel (sección "Resúmenes", ver 7.4); descargar es manual, con verificación y cifrado, y cada empresa guarda sus archivos.
- [Decidido] Contraseña **una por mes**, generada por el sistema.
  - [Decidido] El sistema la **guarda en el servidor**, cifrada con una llave que vive fuera de la base (variable de entorno), nunca en texto plano en la base ni en los logs (D-134). Riesgo aceptado: quien tome el servidor completo (base y llave) puede abrir los reportes.
- [Decidido] Incluye la ubicación en texto, en un apartado de la plantilla (D-068; D-074; [Pendiente] confirmar que es la dirección del puesto).
- [Decidido] Cada exportación lleva la nota de zona horaria: los días se cuentan y cierran en la hora local de cada puesto (D-090).
- [Pendiente] Plantilla y logos (los proporciona la empresa).
- [Decidido, parte 9a] Vista previa en el panel (sección "Reportes", D-136; criterios de Claude que se pueden cambiar):
  - Se elige empresa, lugar (una zona, una ciudad o un servicio) y periodo (diario, semanal de lunes a domingo, mensual o anual) con cualquier fecha del periodo.
  - Solo entran días ya cerrados en todos los puestos; si el periodo no ha terminado, el reporte lo dice y llega hasta el último día cerrado.
  - Cada día sale en el reporte del lugar donde la persona tenía su puesto ese día (cambios de puesto con fecha). Los días fuera de su alta y su baja no salen.
  - Por persona y día: entrada, comida (sí o no, y de qué hora a qué hora), salida, casilla de incidencias (sí o no, con cuáles), observaciones (vacaciones, descanso, falta marcada o quitada con la fecha y hora en que se registró, horas corregidas) y ubicación en texto: el puesto con su servicio, ciudad y zona, sin dirección (D-138). Los lugares se capturan en Catálogos y la persona se vincula a un puesto.
  - Diario, semanal y mensual llevan el detalle por día y un resumen por persona. El **anual** lleva la **información general de los 12 meses** (personas, días que debían trabajar, asistencias, faltas, retardos, salidas faltantes, incidencias de comida, vacaciones y días sin calcular, con el total del año; D-138) y debajo el resumen de cada persona por mes.
  - La vista previa no queda en la bitácora (es una consulta, como Asistencia).

### 7.1 Verificación obligatoria antes de exportar [Decidido]

Aplica a la exportación manual y al reporte automático:

1. Vista previa completa del documento.
2. Lista de **anomalías** al inicio (faltas, retardos, salidas faltantes, comida incompleta). Cada una se marca como "Revisada" o "Corregir".
3. El botón de exportar se activa solo cuando: se recorrió el documento hasta el final **y** pasaron mínimo **60 segundos** **y** todas las anomalías están revisadas.
4. Pregunta final: "¿Está seguro de que el formato es correcto?" → **Sí**: exporta · **No**: abre la edición.
5. Queda en bitácora: quién validó, cuándo, cuánto tiempo y qué corrigió.

[Decidido, parte 9b] Cómo funciona (D-139; los detalles marcados como criterio de Claude se pueden cambiar):

- Desde la vista previa, "Verificar para exportar" abre la verificación del reporte (empresa, lugar y periodo). Cada administrador tiene la suya; si ya había una en curso del mismo reporte, se retoma con sus marcas, y el tiempo y el recorrido empiezan de nuevo.
- **Anomalía** = un día con la casilla de incidencias en "Sí": falta, retardo, salida faltante, incidencias de comida, fuera de puesto, checó en vacaciones, checadas anómalas y días que no se pudieron calcular (criterio de Claude: todas las que el reporte marca, no solo las cuatro del punto 2).
- Las anomalías se marcan como "Revisada" **por persona** (usuario); cada día lleva "Corregir", que abre a la persona en otra pestaña. Una anomalía ya revisada en Incidencias cuenta como revisada (usuario).
- El servidor guarda la **huella** del contenido. Si el reporte cambia a media verificación (se corrige algo o cierra un día más), las marcas que siguen valiendo se conservan; las anomalías nuevas se marcan; los 60 s y el recorrido empiezan de nuevo (usuario).
- Una marca vale por anomalía (día y tipo): si una corrección cambia la hora pero el día sigue con la misma anomalía, la marca sigue valiendo (criterio de Claude).
- Los 60 s los cuenta el servidor (ajuste `REPORTES_SEGUNDOS_VERIFICACION`). Si la página se vuelve a abrir después de 10 minutos sin actividad, el tiempo y el recorrido empiezan de nuevo (criterio de Claude: el servidor no sabe si la pestaña está a la vista).
- El recorrido cuenta cuando, después de ver el inicio del reporte, se llega a su final (saltar directo al final no cuenta); sin JavaScript hay un botón al final. El servidor vuelve a comprobar todo al confirmar.
- Riesgo que queda: marcar "Revisada" y llegar al final los manda el navegador del administrador; el servidor comprueba que sean sobre el contenido vigente, no que de verdad lo haya leído.
- "Sí, el formato es correcto" deja la verificación confirmada y una entrada **REPORTE_VERIFICADO** en la bitácora: quién, cuándo, el reporte, segundos con el reporte a la vista, personas, anomalías, personas marcadas y correcciones hechas por ese administrador a personas del reporte mientras verificaba (las que dicen su día, solo si es del periodo). Sin nombres ni datos personales. "No" regresa a las anomalías.
- Exportar a Excel y PDF: ver 7.2.

### 7.2 Exportar cifrado [Decidido, parte 9c]

D-134, D-143, D-144; los detalles marcados como criterio de Claude se pueden cambiar.

- Se descarga desde la constancia de la verificación ("Descargar Excel" o "Descargar PDF"). El servidor exporta solo si la verificación de ese administrador está confirmada **y** el contenido sigue siendo el que se verificó (misma huella); si algo cambió, pide verificar otra vez.
- **Contraseña del mes en que se exporta** (usuario), en la hora del centro del país. La genera el sistema la primera vez que se necesita: 16 letras y números en 4 grupos (`XXXX-XXXX-XXXX-XXXX`), sin I, L, O, 0 ni 1 (criterio de Claude). No cambia en el mes.
- Se guarda cifrada (AES-256-GCM) con la llave `REPORTES_LLAVE` (variable de entorno, 32 bytes en base64), atada a su mes. La tabla es de solo inserción. Sin llave válida no se exporta y Reportes lo avisa; si se cambia la llave, las contraseñas guardadas ya no se pueden leer.
- **Cualquier administrador** la ve en Reportes con "Mostrar contraseña" (usuario). Cada consulta queda en la bitácora (**REPORTE_CONTRASENA_VISTA**, con el mes, nunca la contraseña).
- Excel: cifrado nativo de Office (ECMA-376 Agile: AES-256, SHA-512, 100 000 vueltas sobre la contraseña). Al salir se descifra en memoria y se compara con el original. PDF: AES-256 del estándar PDF (revisión 6), indicado de forma explícita; la contraseña de dueño es aleatoria y no se guarda.
- Todo se arma y se cifra en memoria; el archivo sin cifrar nunca se escribe en disco y solo sale el cifrado (D-144).
- En Excel ningún texto se vuelve fórmula; los que empiezan con `=`, `+`, `-` o `@` llevan además la comilla de texto de Excel. En PDF los textos se escapan.
- Nombre del archivo: tipo de reporte, empresa, lugar y fecha de inicio, en minúsculas y con guiones (por ejemplo, `reporte-mensual-<empresa>-<lugar>-2026-11-01.xlsx`); nunca la contraseña.
- Cada descarga queda en la bitácora (**REPORTE_EXPORTADO**): quién, el reporte, el formato y de qué mes es la contraseña; sin nombres ni la contraseña.
- La contraseña no aparece en los reportes de error del servidor (variables marcadas como sensibles).
- Riesgos que quedan:
  - El cifrado de Excel lo hace msoffcrypto-tool, que sus autores marcan como experimental. Lo cubren pruebas automáticas (cifrar, descifrar y comparar; algoritmo en el encabezado; contraseña incorrecta no abre). Falta abrirlo a mano en Excel y LibreOffice.
  - Esa librería arma la llave AES-256 del contenido con 128 bits al azar y el resto fijo. No es atacable en la práctica; lo más débil es la contraseña (unos 80 bits, con 100 000 vueltas de SHA-512).
  - Los archivos ya exportados con una contraseña que se perdió (ver 7.3) no se pueden abrir si nadie la guardó: el sistema no la puede recuperar.
- Pendiente: plantilla y logos de la empresa. (El reporte mensual automático, 9d, se cerró con D-146.)

### 7.3 Llave perdida a mitad de mes [Decidido por el usuario, D-145]

- Si la llave `REPORTES_LLAVE` se pierde o se cambia, la contraseña guardada del mes ya no se lee y no se exporta. Reportes lo avisa y ofrece **"Pedir contraseña nueva"**.
- Para pedirla, el administrador escribe **su propia contraseña de entrada** al sistema. Tiene el mismo límite de intentos que al cambiar la contraseña (5 en 15 minutos; luego, 15 minutos de bloqueo y una entrada `ACCESO_BLOQUEADO`).
- Cada mes tiene la contraseña original y **2 reemplazos** (`REPORTES_REEMPLAZOS_MES`). Si se gastan, **se permite otro con aviso**: la pantalla lo advierte antes y la bitácora lo marca como fuera del límite.
- Solo se ofrece cuando hace falta: con una llave válida que no abre la contraseña vigente. Si la llave abre, si todavía no hay contraseña del mes o si no hay llave, se rechaza.
- El reemplazo es una versión nueva del mes (la original es la 1); vale la más reciente. Las anteriores no se borran ni se cambian.
- Se muestra la contraseña nueva en ese momento y queda en la bitácora `REPORTE_CONTRASENA_RESTABLECIDA`: quién, el mes, el número de reemplazo y si fue fuera del límite. Ni la contraseña nueva ni la del administrador.
- Los archivos ya exportados ese mes siguen con la contraseña anterior; los nuevos llevan la nueva. Cada mes empieza con sus propios reemplazos.
- Operación: todos los contenedores del sistema deben tener la misma llave. Si conviven dos con llaves distintas (por ejemplo, a media actualización en Coolify), cada uno vería que la llave no abre la contraseña del otro.

### 7.4 Resúmenes de la semana y del mes [Decidido por el usuario, D-153]

- Sección "Resúmenes" del menú, con enlace desde el Inicio. Solo lectura; no genera archivos.
- Pestañas **Semana** (lunes a domingo) y **Mes**. Al entrar, la semana o el mes de hoy; botones al periodo anterior, al siguiente y al de hoy. Al cambiar de pestaña desde el periodo de hoy se va al otro periodo de hoy; desde uno pasado, al que contiene su primer día.
- Solo cuentan días ya cerrados en el puesto de cada quien. Si todavía no cierra ningún día del periodo, lo dice y ofrece el anterior.
- Por omisión, todo el personal; filtros de tipo, empresa, zona, ciudad y servicio. El lugar es el **puesto actual** de cada persona (como Asistencia): quien cambió de puesto cuenta todo el periodo en el actual; los reportes sí siguen el historial de puestos (criterio de Claude).
- Números: asistencia (asistencias entre días que debían trabajar), personas, días que debían trabajar, asistencias, faltas, retardos, salidas faltantes, incidencias de comida, días de vacaciones y días sin calcular. Cada uno se compara con **los mismos días del periodo anterior** (del 1 al 13 contra del 1 al 13; un mes más corto se corta en su último día), en palabras: "3 más", "2 menos", "igual", "2.5 puntos menos" (criterio de Claude).
- Gráficas por día (asistencia en porcentaje, faltas y retardos; cada columna lleva a Asistencia de ese día con los filtros), asistencia por zona y los 8 servicios con más faltas (cada barra filtra el resumen), y las **10 personas con más faltas y retardos** con enlace a su ficha.
- Riesgo: el cálculo crece con el número de personas; medido 0.44 s con 120 personas para un mes completo más su comparación (se estima unos 3.5 s con 1000).

## 8. Conservación de documentos [Decidido]

- Los reportes se guardan desde el primer registro del empleado hasta **1 año después de su baja** (coincide con los arts. 804 y 805 de la LFT).
- El sistema calcula la fecha límite de cada documento con la fecha de baja del empleado.
- [Pendiente] Al vencer: ¿se elimina o solo se archiva?
- [Pendiente] Ubicación del almacenamiento: local en el servidor, nube, o ambos.

## 9. Integridad

- Registros de checada **solo de inserción** (no se editan ni se borran).
- Cada registro lleva hora del servidor, celular/puesto, zona horaria del puesto en ese momento (D-046), si fue fuera de su puesto y ubicación (si hay permiso).
- Bitácora de auditoría de todas las acciones de los administradores.

## 10. Infraestructura

- [Decidido] El sistema se aloja en un **VPS en la nube** (pagado por la empresa), no en el servidor de la oficina.
- [Propuesta] Tamaño del VPS: 4 vCPU, 8 GB RAM, 80–160 GB SSD (sobra para 1,000+ empleados, con margen para Coolify).
- [Decidido] Proveedor: **Vultr** (lo contrata la empresa; [Propuesta] centro de datos en Ciudad de México).
- [Propuesta] Ubuntu Server 24.04 LTS + Docker Compose.
- [Propuesta] **Coolify** (instalado en el mismo VPS) para desplegar y actualizar el sistema, con certificados y respaldos de la base de datos. Su panel solo se abre por la VPN.
- [Propuesta, D-163] Tres alternativas para el despliegue oficial, por elegir con la empresa: A (Coolify, lo de arriba), B (Docker Compose y scripts en el repositorio, sin Coolify; recomendada por Claude) y C (VPN administrada, Tailscale o NetBird; cambia D-018). Detalle: `docs/DESPLIEGUE.md`, 1.1.
- [Decidido, D-164] Cada cambio pasa por la integración continua de GitHub (estilo, tipos, pruebas con PostgreSQL, vulnerabilidades conocidas, secretos en el historial e imagen de producción) antes de unirse a `main`. Detalle: `docs/DEVSECOPS.md`.
- [Decidido] Requisito: **solo los dispositivos de A&B pueden llegar al sistema.** El sistema no debe ser visible para nadie más.
- [Decidido] VPN **WireGuard**, con el Dell de la oficina conectado para dar acceso desde la oficina.
- [Decidido] El servidor WireGuard corre **en el VPS**, junto al sistema. El Dell se conecta como un dispositivo más.
- [Propuesta] Administración de la VPN con **wg-easy** (panel web que genera un código QR por dispositivo):
  - Celulares: app WireGuard con "VPN siempre activa". Solo el tráfico hacia el sistema pasa por la VPN; el resto del internet del celular no se toca.
  - Computadoras de los administradores: cliente WireGuard instalado. "Cualquier computadora" = cualquier computadora **que tenga su llave VPN**.
  - Firewall del VPS: desde internet solo queda abierto el puerto de WireGuard (UDP), que no responde a quien no tenga llave. El sistema, Coolify, wg-easy y SSH solo escuchan dentro de la VPN.
  - Si se pierde un celular, se revoca su llave desde wg-easy.
  - Alternativa de pago: Tailscale o NetBird (más funciones de administración, costo por dispositivo).
- [Propuesta] El **Dell PowerEdge** de la oficina (32 GB RAM, 2 TB) se reutiliza como **destino de respaldos**: cada noche descarga por la VPN una copia de la base de datos y de los reportes.
- Además, en el propio sistema: cada celular se **activa** una vez con un código del administrador (desde la sección Celulares del panel, D-127; un solo uso, vence a los 15 min configurables) y se puede suspender, reactivar o revocar; los administradores entran con usuario, contraseña y segundo factor obligatorio (app de códigos de 6 dígitos, con códigos de respaldo de un solo uso; D-034, D-035). Hay límite de intentos al activar y al entrar (D-032, D-033), con un tope diario para la app del segundo factor (D-040). Las cuentas se crean desde el servidor con una contraseña temporal por persona, de un solo acceso y con vencimiento de 24 h; en el primer acceso es obligatorio poner una propia de 10 caracteres o más (D-041; plazos y mínimo configurables). Si un puesto se desactiva, sus celulares dejan de entrar (D-036).
- [Decidido, 2026-12-10, D-148] Endurecimiento:
  - La clave de la app del segundo factor se guarda **cifrada** en la base (AES-256-GCM, llave `SEGUNDO_FACTOR_LLAVE` fuera de la base, ligada a su cuenta). Las que estaban en claro siguen sirviendo y se cifran al usarse o con `manage.py cifrar_segundo_factor`. Si se pierde la llave, se entra con un código de respaldo y se vuelve a configurar la app.
  - Una llave mal formada (`SEGUNDO_FACTOR_LLAVE`, `REPORTES_LLAVE`) no deja arrancar el servidor; si falta, `check --deploy` lo avisa.
  - `manage.py limpiar_seguridad`, una vez al día: borra límites de intentos vencidos (nunca un bloqueo vigente), apps del segundo factor sin confirmar de más de un día y sesiones vencidas.
  - El admin (entrar, segundo factor, contraseña) lleva las mismas cabeceras estrictas que el panel (CSP sin nada incrustado, sin caché) y sus botones no envían dos veces.
- [Propuesta] UPS (no-break) y respaldos automáticos diarios **fuera del servidor**.
- [Propuesta] Stack: Django 5.2 LTS + PostgreSQL 17 + PWA. Fases 1 y 2 implementadas en desarrollo, sin desplegar (ver `README.md`).

## 11. Pendientes

1. Retardos→falta, días festivos, turnos y días de descanso distintos del domingo.
2. Catálogos: empresas, zonas, ciudades, servicios, puestos, empleados.
3. Datos reales de zonas, ciudades y servicios (estructura provisional en D-057).
4. PIN (sí / no). Homónimos: solución provisional en D-029, falta la decisión de la empresa.
5. Plantilla del reporte, logos y formato de la ubicación.
6. Almacenamiento de reportes (local / nube) y qué pasa al vencer el plazo.
7. Zona horaria de cada puesto (va en los catálogos).
8. Dominio propio para el certificado HTTPS.
9. **Aprobación del jefe de la empresa** sobre todo lo anterior.
