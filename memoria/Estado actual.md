---
tipo: estado
actualizado: 2026-11-30
ultima_sesion: "[[2026-11-30 S04 - Fase 2 parte 2 celulares]]"
fase: Fase 2 (celular del puesto), en desarrollo
---

# Estado actual

## Dónde nos quedamos

- Fase 1 terminada. Fase 2: partes 1 (dominio), 2 (celulares) y 3 (checadas) implementadas; la parte 2 se amplió con límites de intentos, segundo factor del admin, IP tras el proxy y pruebas de concurrencia (D-032 a D-040). → [[P-015 Fase 2 celular del puesto]]
- Verificación: 438/438 pruebas en Docker; ruff y mypy sin errores; imagen de producción construida.
- Parte 2 confirmada en git (`2ec7263`) y subida a GitHub el 2026-11-30.
- P-016 terminada, con dos revisiones independientes, confirmada en git y subida a GitHub el 2026-11-30.
- Parte 3 (checadas) terminada, revisada, confirmada en git y subida a GitHub el 2026-11-30.
- Especificación en v0.5. Nada aprobado por el jefe.

## Punto exacto (2026-11-30)

- Parte 4 de P-015 terminada, revisada en tres vueltas, confirmada en git y subida a GitHub. Pytest 438/438; navegador 237 comprobaciones, 0 fallos.

## Próximo paso

1. Partes 5 (PWA, D-055), 6 (cabeceras de seguridad y CSP) y 7 (documentación) de P-015, con revisor y autorización antes del commit.
2. Panel del administrador: **avisar al usuario y esperar sus indicaciones antes de escribir código** (D-056); presentar el contenido completo (D-050) e incluir el registro manual (D-051).

## Esperando respuesta del usuario

- Reglas de negocio y catálogos de la empresa, aprobación del jefe. → [[Pendientes]]

## Regla de trabajo

- El dashboard se trabaja con las cinco skills del [[Manual de skills del dashboard]] (D-047).
- Sin datos reales de personal mientras la aplicación esté en desarrollo (D-052).
