---
tipo: estado
actualizado: 2026-12-07
ultima_sesion: "[[2026-12-04 S08 - Panel parte 5c incidencias]]"
fase: Fase 2 completa en desarrollo; panel, partes 1 a 6 en GitHub; parte 7 en curso
---

# Estado actual

## Dónde nos quedamos

- Fases 1 y 2 completas en desarrollo. → [[P-015 Fase 2 celular del puesto]], [[P-016 Alta y contraseña de administradores]]
- Panel, partes 1 a 6 terminadas, revisadas y en GitHub. → [[P-018 Propuesta de paneles RH y supervisor]]
  - Parte 6a (`eac7652`): título del celular según la empresa de la persona.
  - Parte 6b (`a1dd734`): botón "Tengo una duda" en el celular (3 por día, configurable; solo entre la entrada y la salida).
  - Parte 6c (`562866e`): pantalla Mensajes y "Marcar atendido"; limpieza de caracteres invisibles compartida en todos los textos del panel (D-104).
- Parte 7 aprobada (D-105 a D-108): 7a Catálogos, 7b Empleados (con historial de puesto), 7c Horarios, 7d Celulares, 7e Reglas (solo desde hoy), 7f Bitácora y Administradores (solo ver y desactivar).
- Parte 7a (`32e541e`, subida el 2026-12-07): Catálogos (D-109, D-110).
- Parte 7b1 (alta y datos del personal, historial de puesto): terminada y revisada (D-117, D-118), en commit local.
- Última verificación (2026-12-07): pytest 1225/1225; navegador 352 + panel 447; ruff sin errores; mypy con 26 errores previos en tres archivos de pruebas.
- Especificación en v0.13 (con 6c y 7a). Sin desplegar ni probar en un celular real. Nada aprobado por el jefe.
- La base de desarrollo no tiene aplicadas `registros.0004` a `0007`, `catalogos.0003` ni `configuracion.0004`: aplicar `migrate` antes de verla en vivo.

## Próximo paso

1. Subir la 7b1 cuando el usuario lo autorice; después la 7b2 (baja, deshacer baja, cambio de puesto, "Cambios recientes").
2. 7c Registrar asistencia con marcar y quitar falta (D-116, P-019).
2. Parte 7b: Empleados (alta, edición, baja y cambio de puesto con fecha desde, D-106; lleva migración).
3. Despliegue (VPS, dominio, HTTPS, archivos estáticos, VPN, registro del proxy D-092): espera a la empresa. → [[P-010 Infraestructura y acceso privado]]

## Esperando respuesta del usuario o del jefe

- Incidencias: periodo por omisión, las 13 incidencias del filtro y si los días sin calcular deben listarse (D-100).
- Registro manual: salida sin comida, sustitución por una checada posterior y alcance de la lista de personas (D-098).
- Tope de duración de vacaciones y si se bloquea anular en la jornada en curso (D-096).
- Al entrar, mandar directo a `/panel/` (propuesta sin respuesta).
- Turnos de noche o 24 h (D-087). → [[Pendientes]]
- Reglas de negocio y catálogos de la empresa, aprobación del jefe. → [[Pendientes]]

## Reglas de trabajo

- El revisor independiente revisa cada parte antes del commit; la subida requiere autorización.
- Probar también las anomalías mínimas (doble envío, registro distinto, números en lugar de letras, formatos raros), petición del usuario del 2026-12-03.
