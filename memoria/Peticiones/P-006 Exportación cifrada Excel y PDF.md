---
tipo: peticion
id: P-006
estado: definida
creada: 2026-11-26
actualizada: 2026-11-27
aprobado_jefe: false
---

# P-006: Exportación cifrada en Excel y PDF

## Versión vigente

- Excel (.xlsx) con el cifrado nativo de Office (AES-256) y PDF con AES-256; se abren con contraseña en Excel o Acrobat.
- **Un archivo por zona, por empresa y por estado.**
- Contraseña **una por mes**, generada por el sistema. Se muestra al administrador para que la guarde en un lugar seguro fuera del sistema. El sistema no la guarda en texto plano.
- Pendiente: plantilla del formato y logos (los dará la empresa).

Relacionadas: [[P-007 Verificación obligatoria antes de exportar]], [[P-008 Reporte mensual automático]]

## Historial

- **2026-11-26** Petición original: exportar a Excel y PDF cifrados con AES-256; el administrador abre con contraseña ("se deducirá más adelante").
- **2026-11-27** Se define: uno por zona, empresa y estado; contraseña mensual generada por el sistema.
