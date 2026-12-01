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

## Propuesta de contenido (2026-11-30, sin respuesta del usuario)

| Sección | Contenido | Origen |
|---|---|---|
| Inicio | Presentes, en comida, retardos, faltas y salidas faltantes de hoy; anomalías por revisar | Pedido |
| Personal | Guardias y limpieza. Filtros: nombre con sugerencias, zona, estado, empresa, servicio, puesto, día y mes | Pedido |
| Ficha del empleado | Días, horas, incidencias y correcciones | Propuesta |
| Registro manual | Registrar la hora de un guardia; queda con su zona en los reportes ([[P-017 Registro manual desde el panel]]) | Pedido, firme |
| Correcciones | Ajustar o anular sin borrar el original, con autor y motivo | Pedido |
| Catálogos | Empleados, horarios, puestos, servicios, empresas y estados | Propuesta, necesaria |
| Celulares | Generar códigos y revocar (hoy en el admin de Django) | Propuesta |
| Reportes | Excel y PDF cifrados, por zona, empresa y estado; mensual automático; verificación antes de exportar | Pedido |
| Reglas | Tolerancia, días laborales, comida, festivos y tiempo entre checadas | Propuesta |
| Bitácora | Quién hizo qué y cuándo, con filtros | Propuesta |
| Administradores | Crear cuentas y restablecer accesos (hoy desde el servidor) | Propuesta |

Diseño: rojo y negro, limpio y fluido; acceso con contraseña y segundo factor ya existente. Antes de programar, un diseño navegable.

### Preguntas hechas al usuario

1. Qué secciones agrega, quita o cambia, y cuál va primero.
2. Qué quiere ver en Inicio.
3. Datos del registro manual: empleado, puesto, fecha, tipo y hora, motivo.
4. Qué es exactamente una zona (de eso dependen filtros y reportes).
5. Si los 4 administradores pueden hacer todo.
6. Si los reportes van en esta etapa o después, con plantilla y logo.
7. Si se usa solo en computadora o también en celular y tableta.

## Historial

- **2026-11-26** Petición original: dashboard con todos los guardias y trabajadores de limpieza; filtros por nombre, zona, día y mes.
- **2026-11-27** Se definen 4 administradores. La jerarquía queda pendiente de catálogos.
- **2026-11-30** El usuario pide trabajar el dashboard con cinco skills instaladas como manual (D-047).
- **2026-11-30** El usuario pide rojo y negro, fluidez, filtros y registro manual; y que se le diga el contenido completo antes de trabajarlo (D-050, D-051).
- **2026-11-30** Claude avisó al usuario y presentó la propuesta de contenido y siete preguntas, sin escribir código (D-050, D-056). Sesión cerrada sin respuesta todavía.
