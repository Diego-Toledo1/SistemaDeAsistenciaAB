---
tipo: estado
actualizado: 2026-12-02
ultima_sesion: "[[2026-12-02 S06 - Panel parte 3 base]]"
fase: Fase 2 completa en desarrollo; panel del administrador, partes 1 a 3
---

# Estado actual

## Dónde nos quedamos

- Fases 1 y 2 completas en desarrollo: dominio, celulares, checadas, pantallas del empleado, instalación como aplicación, cabeceras de seguridad, acceso de administradores con segundo factor y contraseña temporal. → [[P-015 Fase 2 celular del puesto]], [[P-016 Alta y contraseña de administradores]]
- Panel: parte 1 (`56b0823`) y parte 2, cálculo del día para todo el personal, subidas con autorización (2026-12-02). Diseño aprobado en `32493fd`.
- Verificación de la parte 2: pytest 580/580 en Docker, navegador 267 sin fallos, ruff y mypy sin errores; dos revisiones independientes con sus hallazgos corregidos.
- Panel, parte 3 (base: acceso, menú, modos claro y oscuro) terminada el 2026-12-02: revisada por un revisor independiente con sus hallazgos corregidos (D-089), pytest 603/603, navegador 267 + panel 41, ruff y mypy sin errores; commit y subida autorizados por el usuario.
- Sin desplegar y sin probar en un celular real. Especificación en v0.8. Nada aprobado por el jefe.

## Próximo paso

1. **Panel, parte 4** (Inicio con el personal del día), con autorización del usuario. Plan en [[P-018 Propuesta de paneles RH y supervisor]]. Plan en [[P-018 Propuesta de paneles RH y supervisor]]. Cada caso aislado debe poder resolverse desde el panel (D-088). La base local de trabajo aún no tiene aplicadas las migraciones de la parte 1.
2. Usar el [[Manual de skills del dashboard]] (D-047) e incluir el registro manual, requisito firme (D-051, [[P-017 Registro manual desde el panel]]).
3. Despliegue (VPS, dominio, HTTPS, archivos estáticos, VPN): espera a la empresa. → [[P-010 Infraestructura y acceso privado]]

## Esperando respuesta del usuario

- Turnos de noche o 24 h (la parte 2 quedó con solo turnos de día, D-087). → [[Pendientes]]
- Reglas de negocio y catálogos de la empresa, aprobación del jefe. → [[Pendientes]]

## Reglas de trabajo

- El revisor independiente revisa cada parte antes del commit; el commit y la subida requieren autorización.
- Sin emojis; registro como reporte técnico (D-042).
- Sin datos reales de personal mientras la aplicación esté en desarrollo (D-052).
