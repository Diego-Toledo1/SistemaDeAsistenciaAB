---
tipo: peticion
id: P-006
estado: en-desarrollo
creada: 2026-11-26
actualizada: 2026-12-10
aprobado_jefe: false
---

# P-006: Exportación cifrada en Excel y PDF

## Versión vigente

- Excel (.xlsx) con el cifrado nativo de Office (AES-256) y PDF con AES-256; se abren con contraseña en Excel o Acrobat.
- **Un archivo por zona, por ciudad y por servicio** (D-068): diario, semanal, mensual y anual. Por guardia: comida sí o no y hora, incidencias con casilla y ubicación en texto.
- Contraseña **una por mes**, generada por el sistema y **guardada en el servidor** (cifrada con una llave fuera de la base), para mayor facilidad (D-134).
- Cada exportación lleva una nota de zona horaria: los días se cuentan y cierran en la hora local de cada puesto (D-090, pedido por el usuario el 2026-12-03).
- La contraseña es la del **mes en que se exporta**; cualquier administrador la ve en Reportes y cada consulta queda en la bitácora (D-143).
- Exporta solo un reporte con la verificación confirmada y el mismo contenido (P-007). Todo en memoria: el archivo sin cifrar nunca toca el disco; pypdf con AES-256 explícito; el cifrado de Excel (msoffcrypto-tool, experimental) con pruebas de ida y vuelta (D-144).
- Llave perdida a mitad de mes: original y 2 reemplazos por mes; se piden con la contraseña de entrada del administrador; pasado el límite se permite con aviso en la bitácora (D-145, ESPECIFICACION 7.3).
- Hecho en la parte 9c (ESPECIFICACION 7.2). Falta abrir una muestra a mano en Excel y LibreOffice.
- Pendiente: plantilla del formato y logos (los dará la empresa).

Relacionadas: [[P-007 Verificación obligatoria antes de exportar]], [[P-008 Reporte mensual automático]]

## Historial

- **2026-11-26** Petición original: exportar a Excel y PDF cifrados con AES-256; el administrador abre con contraseña ("se deducirá más adelante").
- **2026-11-27** Se define: uno por zona, empresa y estado; contraseña mensual generada por el sistema.
- **2026-12-01** Cambio: antes zona, empresa y estado, mensual; ahora zona, ciudad y servicio, en cuatro periodos (D-068).
- **2026-12-03** Agregado: nota de zona horaria en cada exportación (motivo: lo pidió el usuario al revisar el panel; D-090).
- **2026-12-09** Cambio: antes el sistema no guardaba la contraseña mensual; ahora se guarda en el servidor, cifrada (motivo: el usuario lo pidió "para mayor facilidad"; D-134). Plan de la parte 9 aprobado (D-135).
- **2026-12-09** Cambio: antes el anual solo traía el resumen de cada persona por mes; ahora también la información general de los 12 meses (motivo: lo pidió el usuario; D-138).
- **2026-12-10** Definido: contraseña del mes en que se exporta y la ve todo administrador (D-143). Librerías: XlsxWriter, msoffcrypto-tool, reportlab, pypdf.
- **2026-12-10** Agregado: prueba de ida y vuelta del cifrado de Excel y revisión a mano en Excel y LibreOffice; nada sin cifrar en disco; AES-256 explícito en pypdf (motivo: lo pidió el usuario; D-144).
- **2026-12-10** Agregado: si se pierde la llave, 2 reemplazos al mes con la contraseña de entrada del administrador; pasado el límite, se permite con aviso. Formato de 16 caracteres confirmado (motivo: lo pidió el usuario; D-145).
