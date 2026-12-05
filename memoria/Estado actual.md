---
tipo: estado
actualizado: 2026-12-04
ultima_sesion: "[[2026-12-04 S08 - Panel parte 5c incidencias]]"
fase: Fase 2 completa en desarrollo; panel, partes 1 a 5 en GitHub
---

# Estado actual

## Dónde nos quedamos

- Fases 1 y 2 completas en desarrollo. → [[P-015 Fase 2 celular del puesto]], [[P-016 Alta y contraseña de administradores]]
- Panel, partes 1 a 5 terminadas, revisadas y en GitHub:
  - Parte 4 (`20d290b`): Inicio, Empleados, panel del empleado y Asistencia (D-090 a D-093).
  - Parte 5a (`d193055`): registrar y cancelar vacaciones; corregir checadas (ajustar o anular) desde el panel del empleado (D-095, D-096).
  - Parte 5b (`02bba77`): registro manual completo, corregible, y el celular cuenta los registros manuales (D-097, D-098). Migración `registros.0004`.
  - Parte 5c (`f0fe1de`, subida el 2026-12-04): Incidencias con filtros, "Marcar revisada" con comentario e "Incidencias por revisar" en el Inicio (D-099, D-100). Migración `registros.0005`.
- Última verificación (2026-12-04): pytest 924/924; navegador 267 + panel 289 (una de cuatro corridas se cortó por una espera de 30 s, probablemente en la prueba del celular; las otras tres pasaron); ruff y mypy sin errores.
- Motivo, comentario y ubicación exigen al menos una palabra con letras (petición del usuario de probar anomalías, D-098).
- Especificación en v0.12. Sin desplegar ni probar en un celular real. Nada aprobado por el jefe.
- La base de desarrollo tiene datos inventados (`sembrar_prueba`) y aún no tiene aplicadas `registros.0004` y `0005`: aplicar `migrate` antes de verla en vivo.

## Próximo paso

1. Parte 6 del panel: botón "Tengo una duda" en el celular, título por empresa y pantalla Mensajes (pedir autorización y presentar plan). → [[P-018 Propuesta de paneles RH y supervisor]]
2. Despliegue (VPS, dominio, HTTPS, archivos estáticos, VPN, registro del proxy D-092): espera a la empresa. → [[P-010 Infraestructura y acceso privado]]

## Esperando respuesta del usuario o del jefe

- Incidencias: periodo por omisión (7 días naturales o 6 laborales y hoy), las 13 incidencias del filtro y si los días sin calcular deben listarse (D-100).
- Registro manual: salida sin comida, sustitución por una checada posterior y alcance de la lista de personas (D-098).
- Tope de duración de vacaciones y si se bloquea anular en la jornada en curso (D-096).
- Al entrar, mandar directo a `/panel/` (propuesta sin respuesta).
- Turnos de noche o 24 h (D-087). → [[Pendientes]]
- Reglas de negocio y catálogos de la empresa, aprobación del jefe. → [[Pendientes]]

## Reglas de trabajo

- El revisor independiente revisa cada parte antes del commit; la subida requiere autorización.
- Probar también las anomalías mínimas (doble envío, registro distinto, números en lugar de letras, formatos raros), petición del usuario del 2026-12-03.
- Documentar en Obsidian todo lo que se hace, corrige y cambia.
- Sin emojis; registro como reporte técnico (D-042).
- Sin datos reales de personal mientras la aplicación esté en desarrollo (D-052).
