---
tipo: estado
actualizado: 2026-12-09
ultima_sesion: "[[2026-12-09 S09 - Panel parte 7c registrar asistencia]]"
fase: Fase 2 completa en desarrollo; panel, partes 1 a 7c en GitHub; Horarios en commit local
---

# Estado actual

## Dónde nos quedamos

- Fases 1 y 2 completas en desarrollo. → [[P-015 Fase 2 celular del puesto]], [[P-016 Alta y contraseña de administradores]]
- Panel, partes 1 a 6, 7a, 7b1, 7b2 y 7c en GitHub (7c: `64839ef`, subida el 2026-12-09). → [[P-018 Propuesta de paneles RH y supervisor]], [[P-019 Quitar falta y falta manual]]
- Parte de Horarios (D-124 a D-126) terminada, revisada y en commit local:
  - Sección "Horarios": lista con personas hoy, gráfica por hora de entrada, aviso de quién no tiene horario; agregar, renombrar (las horas solo si nunca se asignó), desactivar y reactivar.
  - Historial de horario de solo inserción (migración `personal.0005`, no reversible en producción).
  - "Cambiar horario" en la ficha y "Asignar horario" donde un día sale sin horario, con fecha desde (pasada o hasta 60 días adelante) y motivo; sale en "Cambios recientes".
- Última verificación (2026-12-09):
  - pytest 1423/1423.
  - Navegador: celular 352 y panel 631.
  - ruff sin errores.
  - mypy con los 26 errores previos en tres archivos de pruebas.
  - Sin migraciones pendientes de generar.
- Especificación en v0.15. Sin desplegar ni probar en un celular real. Nada aprobado por el jefe.
- La base de desarrollo no tiene aplicadas estas migraciones: `registros.0004` a `0007`, `catalogos.0003`, `configuracion.0004` ni `personal.0003` a `0005`. Hay que correr `migrate` antes de verla en vivo.

## Próximo paso

1. Subir Horarios cuando el usuario lo autorice.
2. Siguiente parte (orden D-116): Celulares; después Reglas, Bitácora y Administradores.
3. Despliegue (VPS, dominio, HTTPS, archivos estáticos, VPN, registro del proxy D-092): espera a la empresa. → [[P-010 Infraestructura y acceso privado]]

## Esperando respuesta del usuario o del jefe

- Incidencias: periodo por omisión, las 13 incidencias del filtro y si los días sin calcular deben listarse (D-100).
- Registro manual: salida sin comida, sustitución por una checada posterior y alcance de la lista de personas (D-098).
- Tope de duración de vacaciones y si se bloquea anular en la jornada en curso (D-096).
- Al entrar, mandar directo a `/panel/` (propuesta sin respuesta).
- Turnos de noche o 24 h (D-087). → [[Pendientes]]
- Criterios de la 7c (D-122) y de Horarios (D-125), que se pueden cambiar.
- Reglas de negocio y catálogos de la empresa, aprobación del jefe. → [[Pendientes]]

## Reglas de trabajo

- El revisor independiente revisa cada parte antes del commit; la subida requiere autorización.
- Probar también las anomalías mínimas (doble envío, registro distinto, números en lugar de letras, formatos raros), petición del usuario del 2026-12-03.
