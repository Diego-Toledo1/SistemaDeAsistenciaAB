---
tipo: pendientes
actualizado: 2026-12-21
---

# Pendientes

Lo que se resuelve se marca `[x]` con la fecha y se deja aquí hasta la siguiente sesión; después se puede borrar (queda registrado en [[Decisiones]]).

## Esperando respuesta del usuario o de la empresa

- [x] Regla de comida (2026-11-27: opción B, D-020). → [[P-003 Hora de comida obligatoria]]
- [x] Comida de más de 60 min (2026-11-27: sí es incidencia, D-021). → [[P-003 Hora de comida obligatoria]]
- [x] Tolerancia en la hora de comida (2026-11-27: sin tolerancia, D-022). → [[P-003 Hora de comida obligatoria]]
- [x] Dónde vive el servidor WireGuard (2026-11-27: en el VPS, D-018). → [[P-010 Infraestructura y acceso privado]]
- [ ] ¿Cuántos retardos equivalen a una falta? → [[P-004 Faltas y retardos]]
- [ ] Días festivos: ¿se trabajan? Mientras tanto se capturan en Reglas y cuentan como descanso (D-130). → [[P-004 Faltas y retardos]]
- [x] (2026-12-01, D-064 y D-072) Incapacidades y permisos no se capturan; vacaciones sí. → [[P-004 Faltas y retardos]]
- [ ] Homónimos: qué hacer si dos empleados tienen el mismo nombre completo (provisional: D-029, desempate por puesto). → [[P-002 Identificación del empleado]]
- [ ] PIN: sí o no. → [[P-002 Identificación del empleado]]
- [ ] Catálogos: estados, empresas / servicios, puestos, empleados. → [[P-005 Dashboard del administrador]]
- [ ] Turnos (noche, 12 o 24 h) y descansos distintos del domingo: el usuario lo deja pendiente. → [[P-004 Faltas y retardos]]
- [x] (2026-12-01, D-071) Edad: fecha de nacimiento.
- [x] (2026-12-02, D-086) Número personal = teléfono personal. → [[P-018 Propuesta de paneles RH y supervisor]]
- [x] (2026-12-01, D-072) Vacaciones: se registran y no cuentan como falta. → [[P-004 Faltas y retardos]]
- [x] (2026-12-01, D-073) Dudas: se llama al empleado, no se responden en el celular. → [[P-018 Propuesta de paneles RH y supervisor]]
- [x] (2026-12-02, D-086) Ubicación en texto = dirección del puesto. → [[P-012 Ubicación en el reporte]]
- [x] (2026-12-01, D-075) Zona y ciudad sustituyen a Estado y empresa cliente.
- [x] (2026-12-01, D-078 a D-080) Tres empresas: lugar compartido, acceso de los administradores y título del celular.
- [ ] Tres empresas: datos, logos y razón social. Homónimos de distinta empresa en el mismo puesto: hoy se resuelve con "Pide ayuda".
- [x] (2026-12-01, D-081) Checar en vacaciones: se permite, con incidencia. → [[P-005 Dashboard del administrador]]
- [ ] Zona: estructura provisional zona, ciudad y servicio (D-057); faltan los datos reales de la empresa (zona y ciudad ya existen en el modelo y en Catálogos desde la 7a; se podrán cargar con la importación de Excel, P-022). → [[P-005 Dashboard del administrador]]
- [x] (2026-12-01, D-061 a D-070) Panel: respuestas a las anomalías de la propuesta del usuario. → [[P-018 Propuesta de paneles RH y supervisor]]
- [x] (2026-12-01, D-068) Contenido de los reportes: el usuario decía "entradas y salidas de los guardias"; confirmar si comida, incidencias y personal de limpieza siguen incluidos. → [[P-006 Exportación cifrada Excel y PDF]]
- [ ] Foto de empleados: texto del aviso de privacidad (D-077), almacenamiento privado (D-066). Pillow autorizado (D-082). → [[P-018 Propuesta de paneles RH y supervisor]]
- [ ] Programar la suspensión y reactivación de celulares (D-076). → [[P-015 Fase 2 celular del puesto]]
- [ ] Plantilla del reporte, logos y formato de la ubicación. → [[P-006 Exportación cifrada Excel y PDF]], [[P-012 Ubicación en el reporte]]
- [x] Almacenamiento de reportes (local / nube) y qué pasa al vencer el plazo. → [[P-009 Conservación de documentos]] (2026-12-10: el sistema no guarda reportes; cada empresa guarda sus archivos, D-146)
- [ ] Zona horaria de cada puesto: México tiene varias y los retardos se calculan en la hora local del puesto. Va en los catálogos. → [[P-004 Faltas y retardos]]
- [ ] Dominio propio para el certificado HTTPS (la PWA exige HTTPS aun dentro de la VPN). → [[P-010 Infraestructura y acceso privado]]
- [ ] ¿El día de la baja cuenta como día laboral del empleado? (supuesto actual: sí). → [[P-004 Faltas y retardos]]
- [ ] ¿Se permite marcar la salida sin haber comido? (hoy no, D-025). → [[P-001 Registro de entrada, comida y salida]]
- [x] (2026-11-30, D-036) Puesto inactivo: sus celulares dejan de entrar. → [[P-015 Fase 2 celular del puesto]]
- [x] (2026-11-30, D-037) Revocar pide confirmación. → [[P-015 Fase 2 celular del puesto]]
- [x] (2026-11-30, D-038) Un código nuevo no anula los anteriores. → [[P-015 Fase 2 celular del puesto]]
- [x] (2026-11-30, D-041) Contraseña inicial de los administradores. → [[P-016 Alta y contraseña de administradores]]
- [x] (2026-11-30, D-040) Espera tras códigos incorrectos del segundo factor: tope diario. → [[P-015 Fase 2 celular del puesto]]
- [ ] Si un administrador anula una checada por error, ¿el empleado puede volver a marcarla ese día? Hoy la base admite una sola checada de cada tipo por día. Se decide con la pantalla de correcciones. → [[P-001 Registro de entrada, comida y salida]]
- [x] (2026-11-30, D-043) Bloqueo por nombres no encontrados: hoy deja a todo el puesto sin checar 10 min. → [[P-015 Fase 2 celular del puesto]]
- [x] (2026-11-30, D-044) Tiempo mínimo entre checadas del mismo empleado: hoy no hay; una respuesta perdida puede llevar a una salida a comer falsa. → [[P-001 Registro de entrada, comida y salida]]
- [x] (2026-11-30, D-045) Homónimo de visita: en el celular de otro puesto donde hay otra persona con su mismo nombre, se registra a nombre de ella (cruce de D-028 y D-029). → [[P-002 Identificación del empleado]]
- [x] (2026-11-30, D-046) Guardar la zona horaria en cada checada: la zona del puesto es editable y la evaluación del día espera una sola zona. → [[P-004 Faltas y retardos]]
- [x] (2026-12-02, parte 2) Cálculo con la zona de cada checada; reloj atrasado y huecos se marcan como anomalía sin detenerse.
- [ ] (D-088) Historial de puesto del empleado, editable desde el panel: hoy un cambio de puesto a otro huso recalcula sus días anteriores con la zona nueva. → [[P-004 Faltas y retardos]]
- [ ] (D-088) Ajustar y anular un registro manual desde el panel: el modelo `Correccion` hoy solo apunta a checadas originales; hay que permitir que apunte a una corrección (parte 5).
- [ ] (D-088) En el panel, cada anomalía y cada día con error (sin horario, sin reglas) lleva su acción para resolverlo (partes 4, 5 y 7). Sin horario: hecho el 2026-12-09 ("Asignar horario", D-124); sin reglas: hecho el 2026-12-09 (sección Reglas, D-130). → [[P-004 Faltas y retardos]]
- [x] (2026-11-30, D-048 y D-049) Diseño de las pantallas del empleado aprobado con cambios. → [[P-015 Fase 2 celular del puesto]]
- [x] (2026-11-30, D-053) Playwright instalado solo para desarrollo.
- [x] (2026-11-30) Commit de las skills, el manual y el diseño.
- [x] (2026-12-01, D-083) Diseño del panel aprobado por el usuario. → [[P-005 Dashboard del administrador]]
- [x] (2026-12-02, D-086) Cambio de empresa = baja y alta nueva. Falta impedir en la pantalla que se edite la empresa de alguien con checadas (parte 5). → [[P-018 Propuesta de paneles RH y supervisor]]
- [x] (2026-12-02) Panel, parte 1 subida a GitHub.
- [x] (2026-12-02) Panel, parte 2 subida a GitHub.
- [x] (2026-12-02) Panel, parte 3 revisada y subida a GitHub.
- [ ] Rendimiento del Inicio: 1.7 s con 1,000 empleados (lee 20 días para las gráficas). Si molesta, guardar el resultado unos minutos. → [[P-018 Propuesta de paneles RH y supervisor]]
- [x] (2026-12-02, D-089) Entrar por la ruta del admin y después abrir `/panel/`: el usuario confirma que así está bien. → [[P-018 Propuesta de paneles RH y supervisor]]
- [x] (2026-12-03) Panel, parte 4 revisada dos veces y subida a GitHub (`20d290b`). → [[P-018 Propuesta de paneles RH y supervisor]]
- [ ] (D-092) Al desplegar: desactivar o filtrar el registro de consultas de `/panel/` en el proxy (el nombre buscado va en la URL). → [[P-010 Infraestructura y acceso privado]]
- [x] (D-090) Reportes: incluir la nota de zona horaria en cada exportación (parte 9). → [[P-006 Exportación cifrada Excel y PDF]] (2026-12-10: hecho en la 9c, Excel y PDF)
- [x] (2026-12-03) Diseño: lo feo era el admin de Django; `/panel/` le gusta al usuario. Un solo panel para todo: el panel absorbe lo del admin de Django (parte 7).
- [ ] Propuesta sin respuesta: al terminar de entrar, mandar directo a `/panel/` en vez del admin de Django (D-094: el admin se queda como está).
- [x] (2026-12-03) Panel, parte 5a: escrita, revisada (D-096) y subida a GitHub (`d193055`). → [[P-018 Propuesta de paneles RH y supervisor]]
- [ ] (D-096) ¿Las vacaciones tienen una duración máxima? Hoy no hay tope (regla de negocio para el jefe). → [[P-004 Faltas y retardos]]
- [ ] (D-096) Anular una checada de la jornada en curso: hoy se permite con aviso; ¿se bloquea? → [[P-001 Registro de entrada, comida y salida]]
- [x] (2026-12-03, parte 5b) Corregir registros manuales (ajustar o anular, D-097); el panel no deja registrar un tipo que ya existe ese día (no se sustituye); si quedan dos del mismo tipo se marcan y solo se puede anular; doble envío de vacaciones avisa "ya estaban guardadas". → [[P-018 Propuesta de paneles RH y supervisor]]
- [ ] (D-098) Registro manual: exige la secuencia completa igual que el celular (no hay salida sin comida). Si el empleado no marcó comida y olvidó la salida, ¿se permite registrar la salida sin comida? Regla de negocio para el jefe. → [[P-017 Registro manual desde el panel]]
- [ ] (D-098) Una checada del celular posterior a un registro manual del mismo tipo lo sustituye (especificación 4). Con D-098 el celular ya no la ofrece; ¿se mantiene la regla para otros casos? → [[P-017 Registro manual desde el panel]]
- [ ] (D-098) Lista de personas del registro manual: incluye bajas de hasta 366 días; ¿alcance correcto? → [[P-017 Registro manual desde el panel]]
- [ ] (D-098) Pantalla de corregir: con dos checadas del mismo tipo, indicar cuál usa el cálculo. → [[P-018 Propuesta de paneles RH y supervisor]]
- [ ] (D-100) Incidencias: confirmar periodo por omisión (7 días naturales; el diseño decía 6 laborales y hoy), las 13 incidencias en el filtro y que los días que no se pudieron calcular no aparezcan como incidencias. → [[P-018 Propuesta de paneles RH y supervisor]]
- [ ] Prueba de navegador: una corrida de 4 se cortó por una espera de 30 s antes de imprimir resultados (probablemente la del celular, sin cambios en esta parte); las otras 3 pasaron. Vigilar si se repite.
- [x] (2026-12-04) Panel, parte 5 completa (5a, 5b y 5c) y en GitHub (`f0fe1de`). → [[P-018 Propuesta de paneles RH y supervisor]]
- [x] Panel: programar las partes 6 a 9; cada parte se autoriza. (2026-12-10: hechas)
- [x] `tests/integracion/test_concurrencia.py` corrido solo falla (9 a 11 pruebas: la base clonada no tiene columnas de migraciones recientes); en la suite completa pasa. Previo a la parte 6 (comprobado sin los cambios). Investigar. (2026-12-10: pytest-django no preparaba la base de pruebas y el clon salía de la base de trabajo, solo como plantilla y sin escribir en ella; ahora hay un seguro que no clona una base que no sea de pruebas)
- [ ] Celular de 320 px con homónimo (puesto a la vista), empresa de nombre largo y botón de duda: el botón principal queda a la vista solo en parte (hay que desplazar). Revisar con el usuario si molesta.
- [x] mypy: 26 errores previos en pruebas de la parte 5 (tipos del cliente de pruebas y `CorreccionInvalida` sin exportar); antes no se vieron por la caché compartida. Corregir en un commit aparte (pedir autorización). (2026-12-10: `mypy src tests` sin errores; una prueba de exportación usaba el dato asociado viejo y se corrigió)
- [x] (2026-12-07, D-101) Parte 6: plan aprobado; 3 dudas por día, 10 min, comentario al marcar atendido, sin duda después de la salida. → [[P-018 Propuesta de paneles RH y supervisor]]
- [x] Aplicar `registros.0004` a `0007`, `personal.0003`, `personal.0004`, `catalogos.0003` y `configuracion.0004` en la base de desarrollo antes de la siguiente demostración en vivo. → [[P-018 Propuesta de paneles RH y supervisor]] (2026-12-10: la base de desarrollo tiene todas las migraciones)
- [x] (2026-11-30) Parte 4 de P-015 terminada, revisada y subida a GitHub. → [[P-015 Fase 2 celular del puesto]]
- [ ] Servir los archivos estáticos en producción (CSS y JS del celular); va con el despliegue.
- [ ] Aviso de privacidad antes de pedir la ubicación a personal real. → [[P-012 Ubicación en el reporte]]
- [ ] Probar en un celular real con personas mayores la espera de 800 ms y la salida tras dos "Comprobar" fallidos. → [[P-015 Fase 2 celular del puesto]]
- [ ] PWA en un Android real con HTTPS: instalación, permiso de ubicación, VPN cortada. Chrome puede generar la app instalada en servidores de Google con el nombre, los íconos y el dominio (sin datos de empleados): comprobarlo. → [[P-010 Infraestructura y acceso privado]]
- [x] CSP del admin de Django, con el panel (2026-12-10, D-148). → [[P-005 Dashboard del administrador]]
- [ ] Prueba de navegador: el paso posterior a instalar (pantalla de "Ya registraste") falló una vez por tiempo el 2026-11-30 y no se reprodujo (60 repeticiones y 3 corridas completas correctas). Causa no demostrada; si reaparece, la prueba imprime la pantalla.
- [x] (2026-12-09) Parte 7c (Registrar asistencia, marcar y quitar falta) escrita, revisada (D-123) y en commit local. → [[P-019 Quitar falta y falta manual]]
- [x] (2026-12-09, `64839ef`) Subir la 7c a GitHub.
- [ ] (D-122) Revisar con el usuario los criterios de la 7c: falta quitada fuera del porcentaje, marcar solo en días laborales sin vacaciones, ajuste que deja de aplicar si después hay vacaciones o baja. → [[P-019 Quitar falta y falta manual]]
- [x] (D-122) Reportes (parte 9): mostrar en el reporte exportado la falta marcada o quitada con la fecha y hora en que se registró (P-019). → [[P-006 Exportación cifrada Excel y PDF]] (2026-12-10: va en las observaciones del Excel y el PDF)
- [ ] Aprobación del jefe de todo lo anterior.

## Tareas técnicas

- [x] (2026-12-12) Primero en la próxima sesión: comprobar el entorno tras migrar a Windows. (2026-12-14: no aplica, el usuario sigue en Linux) → [[Estado actual]], [[Restaurar en otra computadora]]

- [ ] Contratar el VPS en Vultr (usuario / empresa).
- [x] Inicializar el repositorio git del proyecto (2026-11-27, sin commits todavía).
- [x] Fase 1: pruebas de integración con Docker (2026-11-27, 98/98 tras corregir la prueba del TRUNCATE).
- [x] (2026-11-27, `--ds` en `addopts`) pytest en Docker usaba `config.settings.dev` en vez de `config.settings.test` (la variable de entorno del compose tiene prioridad). → [[P-014 Fase 1 estructura y modelo de datos]] → [[P-014 Fase 1 estructura y modelo de datos]]
- [x] Habilitar Docker para el usuario (2026-11-27; grupo ya aplicado).
- [x] Primer commit (2026-11-27, `35ee155`).
- [x] Fase 2: plan aprobado (2026-11-27) ; partes 1 (dominio) y 2 (celulares y acceso de administradores, 2026-11-30) hechas; partes 3 a 7 hechas (2026-11-30). → [[P-015 Fase 2 celular del puesto]]
- [x] Repositorio remoto privado en GitHub (2026-11-27, `Diego-Toledo1/SistemaDeAsistenciaAB`).
- [x] (2026-11-30) Commit de la parte 2 y subida a GitHub.
- [x] Deshabilitar el botón al enviar en el segundo factor del admin (2026-12-10, D-148; en todo el admin).
- [x] (2026-11-30) P-016 implementada, revisada dos veces y subida a GitHub. → [[P-016 Alta y contraseña de administradores]]
- [x] Cifrar en la base la clave de la app del segundo factor (2026-12-10, D-148; llave `SEGUNDO_FACTOR_LLAVE`).
- [x] (2026-11-30, D-033) Límite de intentos en el inicio de sesión del admin de Django.
- [ ] (D-103) Al desplegar: `log_min_error_statement` en PostgreSQL para que un INSERT fallido no deje en su log el texto de una duda ni la ubicación de una checada. → [[P-010 Infraestructura y acceso privado]]
- [ ] Al desplegar: definir en el `.env` del servidor una `DJANGO_ADMIN_RUTA` propia (sin ella se usa `administracion/`, la de `.env.example`; el `.env` de desarrollo no la define).
- [ ] Al desplegar: poner `DJANGO_PROXIES_CONFIABLES` y comprobar la IP real (la VPN también puede ocultarla).
- [x] Limpieza periódica de `LimiteIntentos` y de apps del segundo factor sin confirmar (2026-12-10: `manage.py limpiar_seguridad`).
- [ ] (despliegue) Programar `limpiar_seguridad` una vez al día (tarea programada de Coolify); generar `SEGUNDO_FACTOR_LLAVE` y correr `cifrar_segundo_factor`; ajustes de producción (HTTPS, HSTS, cookies seguras, DEBUG apagado).
- [x] Escanear secretos con gitleaks (2026-12-21: lo corre la integración continua de GitHub en cada cambio, D-164; no se instaló en la máquina local).
- [x] (2026-11-30, D-034) Segundo factor para los administradores en el admin de Django (la especificación lo pide). → [[P-015 Fase 2 celular del puesto]]
- [x] (2026-12-07, respondidas; ver D-114, D-115 y P-019) Preguntas al usuario sobre la 7b y P-019: aviso inmediato (qué acciones y dónde), qué es "quitar falta" en el reporte, cuándo se marca una falta manual, registro de varios guardias a la vez, horario en el alta, y si "nombre completo" exige al menos nombre y dos apellidos. → [[P-019 Quitar falta y falta manual]]
- [x] (2026-12-07, confirmado) "Quitar falta" hace que el día ya no cuente como falta. → [[P-019 Quitar falta y falta manual]]
- [x] Importar empleados desde Excel (2026-12-10: hecha, D-150 y D-151). → [[P-022 Importar empleados desde Excel]]
- [x] Corregir la fecha de ingreso desde el panel (2026-12-14, hecha con D-155; en GitHub). → [[P-018 Propuesta de paneles RH y supervisor]]
- [x] (2026-12-07, hecho en la 7b2) 7b2: al cambiar de puesto a alguien sin historial (datos sembrados), crear primero su asignación desde el ingreso con el puesto anterior.
- [x] (2026-12-07, hecho en la 7b2) 7b2: deshacer una baja revisa el nombre repetido con `_candado()` y `nombre_repetido` (D-118).
- [x] (2026-12-09, `147f56f`) Subir la parte de Horarios. → [[P-018 Propuesta de paneles RH y supervisor]]
- [ ] Criterios de Horarios (D-125) para revisar con el usuario: jornada mínima de 1 hora, nombre no repetido también contra inactivos, mismo horario rechazado. → [[P-018 Propuesta de paneles RH y supervisor]]
- [ ] Cambio de horario masivo (varias personas a la vez): "después, si hace falta" (D-124). → [[P-018 Propuesta de paneles RH y supervisor]]
- [x] Subir la parte Celulares (commit local del 2026-12-09) cuando el usuario lo autorice. → [[P-018 Propuesta de paneles RH y supervisor]] (2026-12-10: ya está en GitHub, 57837d3)
- [ ] Puesto inactivo: sus celulares hoy muestran la pantalla de activación (pedir código), igual que uno revocado; con el aviso de suspendido (D-127) quizá convenga un aviso parecido ("Este puesto está inactivo"). Proponer al usuario. → [[P-015 Fase 2 celular del puesto]]
- [ ] Criterios de Celulares (D-128) para revisar con el usuario: revocar con motivo, la pantalla de activación también muestra el aviso de suspendido. → [[P-018 Propuesta de paneles RH y supervisor]]
- [x] (2026-12-10, `fb75a36`) Subidos `618dc55` (Bitácora y Administradores) y la 9a.
- [x] (2026-12-09, D-138) Reporte anual: información general de los 12 meses. Falta confirmar si se conserva el detalle por persona y por mes. → [[P-006 Exportación cifrada Excel y PDF]]
- [x] (2026-12-09, D-138) Ubicación del reporte: puesto, servicio, ciudad y zona, sin dirección; los lugares se capturan en Catálogos. → [[P-012 Ubicación en el reporte]]
- [x] Cuatro pruebas dependen del reloj real y fallan cerca de la medianoche del centro (cuando en UTC ya es otro día): `test_dudas.py::test_entrada_por_registro_manual_cuenta` y tres de `test_panel_horarios.py` (fecha fuera de rango, asignar desde Asistencia, asignar toma el día del botón). Comprobado el 2026-12-09 a las 11:01 p.m.: fallan igual sin los cambios de la 9a. Fijar su reloj en un commit aparte (pedir autorización). (2026-12-10: fijadas a mediodía con time-machine; la causa era el "hoy" del puesto en Cancún contra el del centro; prueba del borde agregada)
- [x] (2026-12-10) Skills de ciberseguridad revisadas; guardadas 13 en `.claude/skills/`. → [[P-020 Revisión de ciberseguridad]]
- [ ] Al final del proyecto: pasada completa de ciberseguridad con esas skills (solo contra el servidor local). → [[P-020 Revisión de ciberseguridad]]
- [x] (2026-12-10) Parte 9b (verificación antes de exportar) escrita, revisada (D-140) y subida. → [[P-007 Verificación obligatoria antes de exportar]]
- [ ] (D-140) Revisar con el usuario los criterios de la 9b: 10 minutos de inactividad, recorrido del inicio al final, marcas por anomalía (día y tipo), todas las incidencias cuentan como anomalías. → [[P-007 Verificación obligatoria antes de exportar]]
- [x] (9c) Exportar solo una verificación confirmada cuya huella siga igual (2026-12-10: hecho; la huella ya cubre todo lo que lleva el archivo, también el anual). → [[P-006 Exportación cifrada Excel y PDF]]
- [ ] (9c) Abrir a mano una muestra cifrada en Excel y en LibreOffice: que pida la contraseña y abra bien (D-144). → [[P-006 Exportación cifrada Excel y PDF]]
- [ ] (despliegue) Generar `REPORTES_LLAVE` en el servidor y respaldarla aparte de la base: si se pierde, las contraseñas guardadas no se recuperan. → [[P-006 Exportación cifrada Excel y PDF]]
- [x] (9c, decidir) Qué hacer si se pierde o se cambia `REPORTES_LLAVE` a mitad de mes (2026-12-10: original y 2 reemplazos por mes, pedidos con la contraseña de entrada del administrador; pasado el límite, con aviso; D-145). → [[P-006 Exportación cifrada Excel y PDF]]
- [x] Al final del proyecto (después de toda la lógica): etapa de diseño visual profesional; conservar la distribución (D-142). (2026-12-21: aprobado, D-162) → [[P-021 Diseño visual profesional al final]]

## Pruebas de navegador: antipatrones a corregir (2026-12-10, reglas del usuario)

- [x] (2026-12-14, hecho) Quitar las 44 esperas fijas (`waitForTimeout`): 24 en `tests/navegador/panel.cjs` (sobre todo 350 ms antes de cada captura, por la animación de entrada) y 20 en `pantallas.cjs` (850 ms y demoras de los botones). Cambiarlas por condiciones (`getAnimations()` vacío, `waitForURL`, elemento visible) o desactivar animaciones con `prefers-reduced-motion`; para las demoras propias del celular, controlar el reloj con `page.clock`.
- [x] (2026-12-14, hecho) Colores exactos: `panel.cjs` compara el fondo con `rgb(25, 27, 31)` / `rgb(241, 242, 244)` y las gráficas con `rgb(0, 0, 0)`; `pantallas.cjs` la alerta con `rgb(255, 196, 0)`. Comprobar intención: oscuro distinto de claro, contraste suficiente o valor de la variable CSS del tema.
- [x] (2026-12-14, hecho: se apartan solo los dos avisos exactos de esa página; DEBUG=False queda pendiente) `panel.cjs:762` descarta errores en bloque (`errores.length = previos`) por la página 404 de DEBUG: filtrar solo ese aviso con un patrón específico, o mejor correr esa parte con DEBUG=False.
- [ ] Probar la página 404 de "Salir" con DEBUG=False (hoy se apartan sus dos avisos de desarrollo); requiere servir estáticos sin DEBUG en la prueba.
- [ ] (D-153) Revisar con el usuario los criterios de Resúmenes: lugar por puesto actual, comparación con los mismos días del periodo anterior, tope de 10 personas y 8 servicios. → [[P-008 Reporte mensual automático]]
- [ ] Resúmenes con 1000 personas: estimado 3.5 s el mes completo; si molesta, guardar el resultado unos minutos. → [[P-008 Reporte mensual automático]]
- [ ] Al final del proyecto: escribir en la guía las secciones de las operaciones que ya existían y tomar la captura del panel completo. → [[P-023 Guía del sistema]]
- [ ] Revisar con el jefe: una fecha de ingreso anterior al 01/01/2026 (inicio de las reglas registradas) deja esos días "sin calcular". Decidir si se registran reglas desde antes o si se limita la fecha. → [[P-023 Guía del sistema]]
- [ ] Al arrancar con datos reales: en la importación, la fecha de ingreso de cada persona debe ser la del día en que empieza a usarse el sistema (no su antigüedad en la empresa), o el sistema le contará los días anteriores. Confirmar con el usuario antes de importar. → [[P-022 Importar empleados desde Excel]]

## Traspaso (2026-12-21)

Las preguntas para el nuevo responsable están numeradas en [[Para quien continúe]] (Q-01 a Q-21); ahí se anotan las respuestas.

- [ ] Elegir la alternativa de despliegue: A, B o C (D-163). B está solo documentada; construirla (compose de producción, scripts, gunicorn, WhiteNoise) se ofreció el 2026-12-21 y queda a decisión. → [[P-010 Infraestructura y acceso privado]]
- [ ] Proteger `main` en GitHub: requiere GitHub Pro o transferir a una organización de pago (D-168). Alertas de Dependabot ya activadas. Transferir el repositorio a la empresa (`docs/DEVSECOPS.md`, 3). → [[P-024 Traspaso del proyecto]]
- [x] Ver la primera corrida de la integración continua en GitHub y corregir lo que marque (2026-12-21: cinco revisiones en verde después de excluir un falso positivo de gitleaks, D-164). → [[P-024 Traspaso del proyecto]]
- [ ] Quitar la excepción de CVE-2026-137940 (Pillow 13.0.0) en `.github/workflows/ci.yml` cuando salga la versión corregida; Dependabot la propondrá (D-166). → [[P-024 Traspaso del proyecto]]
- [ ] Monitoreo: registros del servidor sin datos personales, alerta si el sistema no responde o falla el respaldo. → [[P-024 Traspaso del proyecto]]
