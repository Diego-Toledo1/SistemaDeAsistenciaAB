---
tipo: estado
actualizado: 2026-12-01
ultima_sesion: "[[2026-12-01 S05 - Definición y diseño del panel]]"
fase: Fase 2 completa en desarrollo; panel del administrador, parte 1
---

# Estado actual

## Dónde nos quedamos

- Fases 1 y 2 completas en desarrollo: dominio, celulares, checadas, pantallas del empleado, instalación como aplicación, cabeceras de seguridad, acceso de administradores con segundo factor y contraseña temporal. → [[P-015 Fase 2 celular del puesto]], [[P-016 Alta y contraseña de administradores]]
- Último commit de código en GitHub: `7cb0586` (`main`). Notas de cierre de S04 confirmadas y subidas con autorización del usuario (2026-12-01).
- Verificación del último commit: pytest 453/453 en Docker, navegador 267 comprobaciones sin fallos, ruff y mypy sin errores. `npm audit` no respondió el 2026-11-30.
- Sin desplegar y sin probar en un celular real. Especificación en v0.7. Nada aprobado por el jefe.

## Próximo paso

1. **Panel, parte 1** en programación, autorizada (D-083). Plan por partes en [[P-018 Propuesta de paneles RH y supervisor]].
2. Usar el [[Manual de skills del dashboard]] (D-047) e incluir el registro manual, requisito firme (D-051, [[P-017 Registro manual desde el panel]]).
3. Despliegue (VPS, dominio, HTTPS, archivos estáticos, VPN): espera a la empresa. → [[P-010 Infraestructura y acceso privado]]

## Esperando respuesta del usuario

- Confirmar teléfono personal y dirección del puesto como supuestos; turnos de noche o 24 h. → [[Pendientes]]
- Reglas de negocio y catálogos de la empresa, aprobación del jefe. → [[Pendientes]]

## Reglas de trabajo

- El revisor independiente revisa cada parte antes del commit; el commit y la subida requieren autorización.
- Sin emojis; registro como reporte técnico (D-042).
- Sin datos reales de personal mientras la aplicación esté en desarrollo (D-052).
