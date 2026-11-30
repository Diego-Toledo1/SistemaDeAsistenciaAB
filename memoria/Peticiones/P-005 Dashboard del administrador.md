---
tipo: peticion
id: P-005
estado: definida
creada: 2026-11-26
actualizada: 2026-11-30
aprobado_jefe: false
---

# P-005: Dashboard del administrador

## Versión vigente

- Lista de **todos** los guardias y del personal de limpieza.
- Filtros: nombre (con sugerencias mientras se escribe), zona, día, mes, además de estado, empresa y puesto.
- Indicadores del día: presentes, en comida, retardos, faltas, salidas faltantes.
- Correcciones auditadas: el registro original nunca se borra.
- 4 administradores con el mismo nivel de acceso (por ahora).
- Jerarquía: Estado → Empresa / Servicio → Puesto → Empleado. **Los catálogos los dará la empresa después.**
- Diseño fluido y limpio, colores principales **rojo y negro**, con filtros y dashboard (D-050).
- Registro manual de horas por el administrador: [[P-017 Registro manual desde el panel]] (D-051).
- **Antes de escribir código, Claude avisa y espera las indicaciones del usuario (D-056); presenta todo lo que llevará el panel** para ajustarlo con el usuario.
- **Manual obligatorio al trabajarlo:** [[Manual de skills del dashboard]] (D-047).

## Historial

- **2026-11-26** Petición original: dashboard con todos los guardias y trabajadores de limpieza; filtros por nombre, zona, día y mes.
- **2026-11-27** Se definen 4 administradores. La jerarquía queda pendiente de catálogos.
- **2026-11-30** El usuario pide trabajar el dashboard con cinco skills instaladas como manual (D-047).
- **2026-11-30** El usuario pide rojo y negro, fluidez, filtros y registro manual; y que se le diga el contenido completo antes de trabajarlo (D-050, D-051).
