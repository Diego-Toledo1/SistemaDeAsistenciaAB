---
tipo: estado
actualizado: 2026-12-02
ultima_sesion: "[[2026-12-01 S05 - Definición y diseño del panel]]"
fase: Fase 2 completa en desarrollo; panel del administrador, parte 1
---

# Estado actual

## Dónde nos quedamos

- Fases 1 y 2 completas en desarrollo: dominio, celulares, checadas, pantallas del empleado, instalación como aplicación, cabeceras de seguridad, acceso de administradores con segundo factor y contraseña temporal. → [[P-015 Fase 2 celular del puesto]], [[P-016 Alta y contraseña de administradores]]
- Panel, parte 1 (empresas, zonas y ciudades, datos del empleado, vacaciones, datos inventados) revisada, corregida y subida con autorización (2026-12-02). Diseño aprobado en `32493fd`.
- Verificación de la parte 1: pytest 518/518 en Docker, navegador 267 sin fallos, ruff y mypy (caché limpia) sin errores. Las correcciones de la revisión no tuvieron segunda revisión independiente.
- Sin desplegar y sin probar en un celular real. Especificación en v0.7. Nada aprobado por el jefe.

## Próximo paso

1. **Panel, parte 2** (cálculo del día para todo el personal): espera saber si hay turnos de noche o de 24 h. Plan en [[P-018 Propuesta de paneles RH y supervisor]]. La base local de trabajo aún no tiene aplicadas las migraciones de la parte 1.
2. Usar el [[Manual de skills del dashboard]] (D-047) e incluir el registro manual, requisito firme (D-051, [[P-017 Registro manual desde el panel]]).
3. Despliegue (VPS, dominio, HTTPS, archivos estáticos, VPN): espera a la empresa. → [[P-010 Infraestructura y acceso privado]]

## Esperando respuesta del usuario

- Turnos de noche o 24 h; cambio de empresa como baja y alta (recomendado); confirmar teléfono personal y dirección del puesto. → [[Pendientes]]
- Reglas de negocio y catálogos de la empresa, aprobación del jefe. → [[Pendientes]]

## Reglas de trabajo

- El revisor independiente revisa cada parte antes del commit; el commit y la subida requieren autorización.
- Sin emojis; registro como reporte técnico (D-042).
- Sin datos reales de personal mientras la aplicación esté en desarrollo (D-052).
