---
tipo: sesion
numero: 11
fecha: "2026-12-10"
donde: Claude Code (terminal)
---

# S11: Parte 9b, verificación antes de exportar

## Qué se hizo

- Subidos a GitHub `618dc55` (Bitácora y Administradores) y la 9a (`78c9459`, `fb75a36`).
- El usuario pide empezar la 9b. Respuestas (D-139): "Revisada" por persona, lo revisado en Incidencias cuenta, si el reporte cambia se conservan las marcas y se reinician tiempo y recorrido.
- Construido:
  - App `asistencia.reportes` con el modelo `VerificacionReporte` (una en curso por administrador y reporte).
  - `reportes/verificacion.py`: iniciar o retomar, marcar persona, recorrido, confirmar con bitácora `REPORTE_VERIFICADO`.
  - `contenido.py`: anomalías por persona y huella canónica del contenido.
  - Pantallas: "Verificar para exportar" en la vista previa, verificación, pregunta final y constancia. JavaScript con cuenta regresiva, recorrido y "Revisada" sin recargar.
  - Bitácora: grupo "Reportes".
- Revisión independiente: 0 altas, 3 medias, 7 bajas; corregidas todas (D-140).
- Verificación final:
  - pytest: 1620 pasan (29 nuevas de la verificación).
  - Navegador: celular 352 y panel 913.
  - ruff sin errores en `src` y `tests`; mypy con los 26 errores previos en pruebas.
  - Sin migraciones pendientes; `manage.py check` sin problemas.
- Especificación v0.20.
- El usuario pide: al terminar la 9b, agregar la skill de ciberseguridad `mukul975/anthropic-cybersecurity-skills` y hacer una pasada con ella.

## Decisiones

- D-139 (usuario), D-140 (criterios de Claude y correcciones de la revisión).

## Peticiones tocadas

- [[P-007 Verificación obligatoria antes de exportar]] (en desarrollo)

## Dónde se quedó

- 9b terminada, revisada, en commit y subida (con autorización del usuario).

## Próxima sesión

1. Skill de ciberseguridad: revisar su contenido, instalarla y hacer la pasada de seguridad.
2. Parte 9c: Excel y PDF cifrados; solo exporta una verificación confirmada cuya huella siga igual.

## Continuación: parte 9c (2026-12-10)

- Librerías (D-143): XlsxWriter, msoffcrypto-tool, reportlab y pypdf[crypto]; pip-audit sin vulnerabilidades. Imágenes de Docker reconstruidas.
- El usuario pidió (D-144): prueba de ida y vuelta del cifrado de Excel y revisión a mano en Excel y LibreOffice; nada sin cifrar en disco; AES-256 explícito en pypdf.
- Hecho:
  - `ContrasenaMensual`, de solo inserción, cifrada con AES-256-GCM y la llave `REPORTES_LLAVE`.
  - `contrasenas.py`, `excel.py`, `pdf.py` y `exportacion.py`.
  - Vistas para descargar y "Mostrar contraseña".
  - Bitácora `REPORTE_EXPORTADO` y `REPORTE_CONTRASENA_VISTA`.
  - ESPECIFICACION 7.2, v0.21.
- Pruebas: 22 nuevas, ordenadas por prioridad. Dos se comprobaron con mutación: la de nada en disco y la de que la contraseña no sale en reportes de error.
- Comprobación externa: `pdfinfo` dice AES-256 y `qpdf` dice R=6; LibreOffice no abre el Excel sin contraseña.
- Revisión independiente: 0 altas, 3 medias, 5 bajas.
  - Corregido: variables sensibles, descifrado de vuelta al cifrar el Excel, `/StmF` y `/StrF` en el PDF, pruebas débiles y `no-store`.
  - Documentado como riesgo: la entropía de la llave de msoffcrypto y la pérdida de la llave a mitad de mes (queda pendiente decidir el procedimiento).
- Verificación:
  - pytest: 1642 pasan.
  - Navegador: celular 352 y panel 913.
  - ruff y mypy limpios; sin migraciones pendientes.

## Continuación: llave perdida (D-145)

- 9c subida a GitHub (c61e4c2), con autorización del usuario.
- Regla del usuario: por mes, la contraseña original y 2 reemplazos, pedidos con la contraseña de entrada del administrador; pasado el límite se permite con aviso. Formato de 16 caracteres confirmado.
- Hecho:
  - `ContrasenaMensual` guarda versiones (migración 0003).
  - Nuevas funciones `estado` y `reemplazar`; nuevo servicio `restablecer_contrasena`, con el límite `admin_cambio`.
  - Formulario en Reportes y bitácora `REPORTE_CONTRASENA_RESTABLECIDA`.
  - ESPECIFICACION 7.3, v0.22.
- Revisión independiente: 0 altas, 0 medias, 5 bajas.
  - Corregido: `sensitive_post_parameters`, "fuera del límite" calculado desde la versión creada, validación de `REPORTES_REEMPLAZOS_MES`, nota sobre contenedores con llaves distintas.
  - El cambio de dato asociado no afecta a nadie: no había filas guardadas.
- Verificación:
  - pytest: 1654 pasan.
  - Navegador: celular 352 y panel 913.
  - Mutaciones comprobadas en los dos filtros de errores.


## Continuación: seguridad y deuda técnica (2026-12-10)

- Correcciones de la revisión independiente (26b5df2): clave alterada cuenta como ilegible (código de respaldo, no error 500); limpieza con candado y nueva comprobación; apps pendientes sin fecha también se limpian.
- Deuda técnica (cea87d1, D-149): pruebas de Horarios y Dudas a mediodía con time-machine (causa: el "hoy" de Cancún contra el del centro cerca de medianoche); prueba del borde agregada; `test_concurrencia` se corre sola y no clona una base que no sea de pruebas; `mypy src tests` limpio.
- Verificación: 1684 pruebas pasan; ruff, formato y mypy limpios; sin migraciones pendientes.
- Sin subir: 3f351aa, 26b5df2, cea87d1 (falta autorización del usuario).
- Siguiente: importación de empleados por Excel (P-022), plan y dependencia por confirmar.

## Cierre (2026-12-10)

- Subido a GitHub hasta 0518b07, con autorización del usuario.
- Plan de importación por Excel aprobado con openpyxl y defusedxml (D-150); queda para la próxima sesión.
- Próxima sesión: programar P-022 y después los resúmenes visuales (D-146).

## Continuación: importación de empleados por Excel (P-022)

- Programada según D-150 y D-151: plantilla, análisis por renglón, creación de lugares y horarios avisando, confirmación todo o nada, análisis firmado y vigente una hora, subida solo en memoria con topes.
- Dependencias nuevas: openpyxl 3.1.5 (usa defusedxml, que ya estaba); pip-audit sin vulnerabilidades.
- `revisar_alta` (empleados) compartida entre el alta de uno por uno y la importación.
- Revisión independiente: 0 altas, 3 medias, 9 bajas. Corregidas: orden de candados unificado (personal antes de la fila del horario, también en el alta de uno por uno), medida falsa de la hoja, números tomados como fechas (y teléfono y nacimiento visibles en el análisis), dígitos no ASCII, horario inactivo con las mismas horas, columna del error, pruebas de Content-Length, CSRF positivo y defusedxml obligatorio. No se agregó una prueba con dos conexiones para el interbloqueo.
- Medido: 1000 personas, 0.9 s el análisis y 10.5 s el registro (en ese tiempo esperan las demás altas y cambios).
- Verificación: 1748 pruebas; navegador 352 + 959; ruff y mypy limpios.
- La demo local se recreó con la imagen nueva (base `asistencia_demo` migrada).
- El usuario dio reglas de pruebas (sin esperas fijas, intención y no valores, no descartar errores, deterministas); los antipatrones de las pruebas de navegador quedaron en Pendientes.
