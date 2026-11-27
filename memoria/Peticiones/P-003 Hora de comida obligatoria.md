---
tipo: peticion
id: P-003
estado: definida
creada: 2026-11-26
actualizada: 2026-11-27
aprobado_jefe: false
---

# P-003: Hora de comida obligatoria

## Versión vigente

- 1 hora de comida diaria, **dentro** de la jornada de 8 h (8 h de presencia = 7 h de trabajo + 1 h de comida).
- **Regla B, registro + incidencia:**
  - El empleado marca "Salir a comer" y "Regresar de comer"; puede regresar cuando quiera (nada se bloquea).
  - Queda como **incidencia** en el reporte si comió **menos de 60 min**, **más de 60 min** o si **no marcó comida** en el día.
  - Las incidencias aparecen en la lista de anomalías de la verificación obligatoria ([[P-007 Verificación obligatoria antes de exportar]]).
- **Sin tolerancia:** cualquier duración distinta de 60 min exactos (59 o 61 min) es incidencia. La tolerancia queda configurable, con valor 0.
- La regla va configurable (A y C siguen disponibles como alternativas si el jefe las pide).

## Historial

- **2026-11-26** Petición original: el sistema debe marcar hora de comida obligatoria de 1 hora.
- **2026-11-26** Claude plantea las opciones A / B / C.
- **2026-11-27** Se define que la comida va dentro de las 8 h. La regla A / B / C sigue sin elegirse.
- **2026-11-27** Cambio: antes la regla estaba sin elegir, ahora **opción B** (registro + incidencia) (motivo: elección del usuario).
- **2026-11-27** Cambio: antes solo menos de 60 min o sin comida eran incidencia, ahora **más de 60 min también** (motivo: decisión del usuario).
- **2026-11-27** Se define: **sin tolerancia** en la comida (Claude sugirió 5 min; el usuario eligió 0).
