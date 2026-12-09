---
tipo: peticion
id: P-019
estado: en-desarrollo
creada: "2026-12-07"
actualizada: "2026-12-09"
aprobado_jefe: false
---

# P-019: Quitar falta y falta manual

## Versión vigente

- Flujo del sistema según el usuario: el empleado registra; se guarda en la base con fecha, quién y dónde; se ve en el panel; ahí el administrador puede corregir toda esa información; después se exporta el reporte del día, semana, mes y año.
- El sistema no es la única fuente de verdad: también hay supervisores (fuera del sistema) que revisan si el personal está en turno. Por eso el panel debe permitir arreglar errores humanos de los guardias.
- **Quitar una falta** con motivo.
- **Registrar una falta manual**: la fecha del registro la pone el sistema y se ve en el reporte exportado.
- Quitar la asistencia ya existe (anular checada, parte 5a).
- Sin categoría de "falta justificada": una falta es solo falta (respuesta del usuario: "Solo marca la falta como falta"). Confirmado por el usuario (2026-12-07): quitar la falta hace que ese día ya no cuente como falta, con motivo y bitácora.
- La falta manual es para engaños o casos específicos: vale aunque el día tenga checadas.
- Sección **Registrar asistencia** en el panel: todo el personal del día que no ha registrado, con lo que dice el sistema ("nunca se registró", "entrada tardía por X tiempo", etc.), para verlo, consultarlo y actuar.
- Aviso inmediato: recuadro "Cambios recientes" en el Inicio (altas, bajas, bajas deshechas, cambios de puesto y faltas quitadas o marcadas, últimos 7 días, quién y cuándo). Aprobado.
- Plan de la 7c (D-121): se amplía Asistencia; la falta marcada deja el día solo como falta (sin retardo ni comida); marcar o quitar se puede deshacer con motivo.

## Historial

- **2026-12-07** Petición original (al responder el plan de la 7b): "el admin puede manipular cualquier info, incluso quitarle la asistencia, porque ojo, también hay supervisores, por eso se deberá de poner en el sistema la opción de quitar falta y el motivo y cuando se registre la falta manual un administrador se pondrá la fecha automática y se podrá ver reflejada en el reporte exportado". → [[P-004 Faltas y retardos]], [[P-017 Registro manual desde el panel]]
- **2026-12-07** Respuestas: (1) "Solo marca la falta como falta"; (2) falta manual para "casos de engaños o simplemente un caso específico"; (3) "una sección del dashboard que tenga registrar asistencia y estén TODOS LOS GUARDIAS que no han registrado [...] y el mismo sistema dirá que nunca se registró, entrada tardía por tanto tiempo, etc."; (4) el recuadro "Cambios recientes" está bien.
- **2026-12-07** El usuario confirma la interpretación de quitar falta y el orden: 7b Empleados, 7c Registrar asistencia (con marcar y quitar falta), después Horarios, Celulares, Reglas, Bitácora y Administradores ("Si arranca").
- **2026-12-09** Plan de la 7c aprobado: ampliar Asistencia; falta marcada "sale con falta y ya" (sin retardo ni comida ese día); deshacer con motivo. (D-121)
