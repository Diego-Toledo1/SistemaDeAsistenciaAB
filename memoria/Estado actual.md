---
tipo: estado
actualizado: 2026-11-30
ultima_sesion: "[[2026-11-30 S04 - Fase 2 parte 2 celulares]]"
fase: Fase 2 (celular del puesto), en desarrollo
---

# Estado actual

## Dónde nos quedamos

- Fase 1 terminada. Fase 2: partes 1 (dominio) y 2 (celulares) implementadas; la parte 2 se amplió con límites de intentos, segundo factor del admin, IP tras el proxy y pruebas de concurrencia (D-032 a D-040). → [[P-015 Fase 2 celular del puesto]]
- Verificación: 284/284 pruebas en Docker; ruff y mypy sin errores; imagen de producción construida.
- Parte 2 confirmada en git (`2ec7263`) y subida a GitHub el 2026-11-30.
- P-016 terminada, con dos revisiones independientes, confirmada en git y subida a GitHub el 2026-11-30.
- Especificación en v0.5. Nada aprobado por el jefe.

## Próximo paso

1. Parte 3 del plan de P-015: checadas. Leer antes las notas del revisor en su historial; reutilizar `seguridad/limites.py`.

## Esperando respuesta del usuario

- Reglas de negocio y catálogos de la empresa, aprobación del jefe. → [[Pendientes]]
