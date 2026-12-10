---
tipo: peticion
id: P-008
estado: definida
creada: 2026-11-26
actualizada: 2026-12-10
aprobado_jefe: false
---

# P-008: Reporte mensual automático

## Versión vigente

- **Solo visual** (D-146): el panel muestra por sí mismo los resúmenes del mes y de la semana, para que el administrador los vea sin armarlos. No genera ni guarda archivos.
- Descargar es aparte y cuando el cliente lo necesite: cualquier reporte, con la verificación obligatoria y cifrado ([[P-007 Verificación obligatoria antes de exportar]], [[P-006 Exportación cifrada Excel y PDF]]).
- El sistema no guarda reportes en el servidor; cada empresa guarda sus archivos (el usuario lo explica en la presentación).

## Historial

- **2026-11-26** Petición original: el reporte se hace automáticamente cada mes, con la misma validación del administrador.
- **2026-12-10** Cambio: antes se generaban el día 1 y quedaban "Pendiente de validación" en un registro de reportes; ahora el mensual y el semanal son solo visuales en el panel y la descarga queda manual (motivo: lo pidió el usuario, "para que no sea tanto show"; D-146).
