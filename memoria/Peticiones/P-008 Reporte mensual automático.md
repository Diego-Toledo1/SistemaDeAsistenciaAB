---
tipo: peticion
id: P-008
estado: hecha
creada: 2026-11-26
actualizada: 2026-12-14
aprobado_jefe: false
---

# P-008: Reporte mensual automático

## Versión vigente

- **Solo visual** (D-146): el panel muestra por sí mismo los resúmenes del mes y de la semana, para que el administrador los vea sin armarlos. No genera ni guarda archivos.
- Diseño (D-153): sección "Resúmenes"; todo el personal con filtros de empresa y lugar; semana y mes en curso con botones a los anteriores; números con diferencia contra el periodo anterior, gráficas por día, por zona y servicio, y las 10 personas con más faltas y retardos.
- Descargar es aparte y cuando el cliente lo necesite: cualquier reporte, con la verificación obligatoria y cifrado ([[P-007 Verificación obligatoria antes de exportar]], [[P-006 Exportación cifrada Excel y PDF]]).
- El sistema no guarda reportes en el servidor; cada empresa guarda sus archivos (el usuario lo explica en la presentación).

## Historial

- **2026-11-26** Petición original: el reporte se hace automáticamente cada mes, con la misma validación del administrador.
- **2026-12-10** Cambio: antes se generaban el día 1 y quedaban "Pendiente de validación" en un registro de reportes; ahora el mensual y el semanal son solo visuales en el panel y la descarga queda manual (motivo: lo pidió el usuario, "para que no sea tanto show"; D-146).
- **2026-12-14** Diseño elegido por el usuario entre opciones de Claude (D-153).
- **2026-12-14** Programada: sección "Resúmenes" (ESPECIFICACION 7.4). Pendiente que el usuario la revise en la demo.
- **2026-12-14** El usuario la revisó: el contenido está bien por ahora (puede cambiar al revisarlo con la empresa); el diseño de gráficas, distribución y colores queda para el final (D-154).
