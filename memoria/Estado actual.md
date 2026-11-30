---
tipo: estado
actualizado: 2026-11-30
ultima_sesion: "[[2026-11-30 S04 - Fase 2 parte 2 celulares]]"
fase: Fase 2 (celular del puesto), en desarrollo
---

# Estado actual

## Dónde nos quedamos

- Fase 1 terminada. Fase 2: partes 1 (dominio), 2 (celulares) y 3 (checadas) implementadas; la parte 2 se amplió con límites de intentos, segundo factor del admin, IP tras el proxy y pruebas de concurrencia (D-032 a D-040). → [[P-015 Fase 2 celular del puesto]]
- Verificación: 374/374 pruebas en Docker; ruff y mypy sin errores; imagen de producción construida.
- Parte 2 confirmada en git (`2ec7263`) y subida a GitHub el 2026-11-30.
- P-016 terminada, con dos revisiones independientes, confirmada en git y subida a GitHub el 2026-11-30.
- Parte 3 (checadas) terminada, revisada, confirmada en git y subida a GitHub el 2026-11-30.
- Especificación en v0.5. Nada aprobado por el jefe.

## Próximo paso

1. Parte 4 de P-015: programar las pantallas del empleado según el diseño aprobado (`diseno/pantallas-empleado.html`, D-048 y D-049).
2. Después de la Fase 2, panel del administrador: presentar antes su contenido completo (D-050) e incluir el registro manual (D-051).
- Leer las notas del revisor en el historial de P-015.

## Esperando respuesta del usuario

- Reglas de negocio y catálogos de la empresa, aprobación del jefe. → [[Pendientes]]

## Regla de trabajo

- El dashboard se trabaja con las cinco skills del [[Manual de skills del dashboard]] (D-047).
- Sin datos reales de personal mientras la aplicación esté en desarrollo (D-052).
