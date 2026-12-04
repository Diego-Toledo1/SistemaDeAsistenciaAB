---
tipo: estado
actualizado: 2026-12-04
ultima_sesion: "[[2026-12-04 S08 - Panel parte 5c incidencias]]"
fase: Fase 2 completa en desarrollo; panel, partes 1 a 5b en GitHub y 5c en commit local
---

# Estado actual

## Dónde nos quedamos

- Fases 1 y 2 completas en desarrollo. → [[P-015 Fase 2 celular del puesto]], [[P-016 Alta y contraseña de administradores]]
- Panel: partes 1 a 4 en GitHub (parte 4: `20d290b`, subida el 2026-12-03): Inicio, Empleados, panel del empleado y Asistencia, de solo consulta. Revisión independiente 2026-12-03 (0 altas, 1 media, 5 bajas); corregidas M1 y B1 a B4, B5 queda para el despliegue (D-090 a D-092). Segunda revisión de las correcciones sin altas ni medias (D-093). pytest 693/693, navegador 267 + panel 146, ruff y mypy sin errores.
- Parte 5a en GitHub (`d193055`): vacaciones y correcciones de checadas desde el panel del empleado, revisada (D-095, D-096).
- Parte 5b en GitHub (`02bba77`): registro manual completo y corrección de registros manuales (D-097, migración `registros.0004`), revisada y corregida (D-098), con batería de anomalías. pytest 837/837, navegador 267 + panel 251, ruff y mypy sin errores.
- **Parte 5c en commit local, sin subir**: lista de incidencias, "Marcar revisada" con comentario e "Incidencias por revisar" en el Inicio (D-099, D-100, migración `registros.0005`), revisada y corregida. pytest 924/924, navegador 267 + panel 289.
- Nota de zona horaria en las consultas (pedida por el usuario); en las exportaciones, cuando se construyan (parte 9).
- Sin desplegar y sin probar en un celular real. Especificación en v0.12. Nada aprobado por el jefe.

## Próximo paso

1. Con autorización: subir la 5c. Después, parte 6 (botón de duda, título por empresa y Mensajes).
2. Despliegue (VPS, dominio, HTTPS, archivos estáticos, VPN, registro del proxy D-092): espera a la empresa. → [[P-010 Infraestructura y acceso privado]]

## Esperando respuesta del usuario

- Subir la 5c a GitHub.
- Incidencias: periodo por omisión, tipos del filtro y días sin calcular (D-100).
- Registro manual: salida sin comida, sustitución por checada posterior y alcance de la lista de personas (D-098).
- Tope de duración de vacaciones y si se bloquea anular en la jornada en curso (D-096).
- Turnos de noche o 24 h (D-087). → [[Pendientes]]
- Reglas de negocio y catálogos de la empresa, aprobación del jefe. → [[Pendientes]]

## Reglas de trabajo

- El revisor independiente revisa cada parte antes del commit; el commit y la subida requieren autorización.
- Sin emojis; registro como reporte técnico (D-042).
- Sin datos reales de personal mientras la aplicación esté en desarrollo (D-052).
