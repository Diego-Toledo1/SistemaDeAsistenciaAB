---
tipo: estado
actualizado: 2026-12-03
ultima_sesion: "[[2026-12-03 S07 - Revision panel parte 4]]"
fase: Fase 2 completa en desarrollo; panel del administrador, parte 4 en commit local
---

# Estado actual

## Dónde nos quedamos

- Fases 1 y 2 completas en desarrollo. → [[P-015 Fase 2 celular del puesto]], [[P-016 Alta y contraseña de administradores]]
- Panel: partes 1, 2 y 3 en GitHub (parte 3: `c26bc35`).
- **Parte 4 en commit local, sin subir a GitHub**: Inicio, Empleados, panel del empleado y Asistencia, de solo consulta. Revisión independiente 2026-12-03 (0 altas, 1 media, 5 bajas); corregidas M1 y B1 a B4, B5 queda para el despliegue (D-090 a D-092). Segunda revisión de las correcciones sin altas ni medias (D-093). pytest 693/693, navegador 267 + panel 146, ruff y mypy sin errores.
- Nota de zona horaria en las consultas (pedida por el usuario); en las exportaciones, cuando se construyan (parte 9).
- Sin desplegar y sin probar en un celular real. Especificación en v0.9. Nada aprobado por el jefe.

## Próximo paso

1. Con autorización del usuario: subir la parte 4 a GitHub. → [[P-018 Propuesta de paneles RH y supervisor]]
2. Parte 5: registro manual, correcciones, incidencias y vacaciones (D-051, D-088, [[P-017 Registro manual desde el panel]]).
3. Despliegue (VPS, dominio, HTTPS, archivos estáticos, VPN, registro del proxy D-092): espera a la empresa. → [[P-010 Infraestructura y acceso privado]]

## Esperando respuesta del usuario

- Autorización para subir la parte 4 a GitHub.
- Turnos de noche o 24 h (D-087). → [[Pendientes]]
- Reglas de negocio y catálogos de la empresa, aprobación del jefe. → [[Pendientes]]

## Reglas de trabajo

- El revisor independiente revisa cada parte antes del commit; el commit y la subida requieren autorización.
- Sin emojis; registro como reporte técnico (D-042).
- Sin datos reales de personal mientras la aplicación esté en desarrollo (D-052).
