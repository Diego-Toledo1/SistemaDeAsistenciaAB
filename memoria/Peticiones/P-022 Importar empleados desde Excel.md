---
tipo: peticion
id: P-022
estado: hecha
creada: 2026-12-10
actualizada: 2026-12-14
aprobado_jefe: false
---

# P-022: Importar empleados desde Excel

## Versión vigente

- En el panel, junto al alta de uno por uno: botón **"Descargar plantilla"** que baja directo el Excel vacío con las columnas correctas (sin contraseña ni pasos extra; no lleva datos), llenarla y subirla.
- El sistema **analiza** el Excel antes de registrar: dice qué va a registrar y, si faltan datos o hay errores, en qué renglón y qué corregir. Se ajusta el Excel y se vuelve a subir. Solo registra con el análisis limpio y la confirmación del administrador (D-147).
- Zonas, ciudades, servicios y puestos que no existan **se crean, avisando** en el análisis (usuario).
- Horarios: la plantilla trae hora de entrada y de salida; si ya hay uno igual se usa, si no se crea, avisando (criterio de Claude, se puede cambiar).

Relacionadas: [[P-018 Propuesta de paneles RH y supervisor]]

## Historial

- **2026-12-10** Petición original: "un apartado para poder importar un excel con los datos y el mismo sistema rellene todo automáticamente"; antes de importar, el dashboard avisa qué se registrará; si faltan datos se avisa y se ajusta el Excel.
- **2026-12-10** Agregado: opción para descargar la plantilla antes de importar, "así nada más" (motivo: que no haya errores; lo pidió el usuario).
- **2026-12-10** Aprobó el plan y las dependencias openpyxl y defusedxml (D-150). Pendiente de programar.
- **2026-12-10** Programada (D-151): plantilla, análisis por fila, creación de lugares y horarios avisando, confirmación todo o nada. Pendiente que el usuario la pruebe con datos reales.
- **2026-12-14** El usuario revisó y confirmó la plantilla: "se rellena de forma sencilla, solo ir poniendo fila por fila lo que dicta el encabezado" (D-152). Sigue pendiente probarla con el Excel real de la empresa y la aprobación del jefe.
