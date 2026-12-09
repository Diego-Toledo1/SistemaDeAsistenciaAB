---
tipo: estado
actualizado: 2026-12-09
ultima_sesion: "[[2026-12-09 S09 - Panel parte 7c registrar asistencia]]"
fase: Fase 2 completa en desarrollo; panel hasta Celulares en GitHub; Reglas en commit local
---

# Estado actual

## Dónde nos quedamos

- Fases 1 y 2 completas en desarrollo. → [[P-015 Fase 2 celular del puesto]], [[P-016 Alta y contraseña de administradores]]
- Panel, partes 1 a 6, 7a, 7b1, 7b2, 7c, Horarios y Celulares en GitHub (Celulares: `57837d3`, subida el 2026-12-09). → [[P-018 Propuesta de paneles RH y supervisor]], [[P-019 Quitar falta y falta manual]]
- Parte Reglas (D-130, D-131) terminada, revisada y en commit local:
  - Sección "Reglas": vigentes hoy, programadas e historial de versiones (quién, cuándo, motivo; "Reemplazada").
  - "Cambiar reglas": versión nueva desde hoy (zona más adelantada) hasta un año adelante; tolerancia, días laborales, comida, tiempo entre checadas, dudas por día y festivos (lista de fechas, cuentan como descanso).
  - Confirmación con antes y después y motivo; avisa si una versión programada después limita el cambio; corregir = otra versión con la misma fecha (vale la última; migración `configuracion.0005`).
- Parte Celulares (D-127 a D-129), ya en GitHub:
  - Sección "Celulares": lista con estado, activación y última checada en la hora del puesto; generar código de activación (se muestra una vez); suspender y reactivar con motivo; revocar con motivo (para siempre).
  - Celular suspendido: aviso fijo sin botones, vuelve solo al reactivarlo; historial del celular de solo inserción (migración `dispositivos.0002`).
  - El admin de Django ya no muestra celulares ni códigos: solo sirve para entrar.
- Parte de Horarios (D-124 a D-126), ya en GitHub:
  - Sección "Horarios": lista con personas hoy, gráfica por hora de entrada, aviso de quién no tiene horario; agregar, renombrar (las horas solo si nunca se asignó), desactivar y reactivar.
  - Historial de horario de solo inserción (migración `personal.0005`, no reversible en producción).
  - "Cambiar horario" en la ficha y "Asignar horario" donde un día sale sin horario, con fecha desde (pasada o hasta 60 días adelante) y motivo; sale en "Cambios recientes".
- Última verificación (2026-12-09):
  - pytest 1500/1500.
  - Navegador: celular 352 y panel 774.
  - ruff sin errores.
  - mypy con los 26 errores previos en tres archivos de pruebas.
  - Sin migraciones pendientes de generar.
- Especificación en v0.17. Sin desplegar ni probar en un celular real. Nada aprobado por el jefe.
- La base de desarrollo no tiene aplicadas estas migraciones: `registros.0004` a `0007`, `catalogos.0003`, `configuracion.0004`, `personal.0003` a `0005` `dispositivos.0002` ni `configuracion.0005`. Hay que correr `migrate` antes de verla en vivo.

## Próximo paso

1. Subir Reglas cuando el usuario lo autorice.
2. Siguiente parte (orden D-116): Bitácora; después Administradores.
3. Despliegue (VPS, dominio, HTTPS, archivos estáticos, VPN, registro del proxy D-092): espera a la empresa. → [[P-010 Infraestructura y acceso privado]]

## Esperando respuesta del usuario o del jefe

- Incidencias: periodo por omisión, las 13 incidencias del filtro y si los días sin calcular deben listarse (D-100).
- Registro manual: salida sin comida, sustitución por una checada posterior y alcance de la lista de personas (D-098).
- Tope de duración de vacaciones y si se bloquea anular en la jornada en curso (D-096).
- Al entrar, mandar directo a `/panel/` (propuesta sin respuesta).
- Turnos de noche o 24 h (D-087). → [[Pendientes]]
- Criterios de la 7c (D-122), de Horarios (D-125), de Celulares (D-128) y de Reglas (D-131), que se pueden cambiar.
- Propuesta: aviso propio para los celulares de un puesto inactivo (hoy piden código). → [[Pendientes]]
- Reglas de negocio y catálogos de la empresa, aprobación del jefe. → [[Pendientes]]

## Reglas de trabajo

- El revisor independiente revisa cada parte antes del commit; la subida requiere autorización.
- Probar también las anomalías mínimas (doble envío, registro distinto, números en lugar de letras, formatos raros), petición del usuario del 2026-12-03.
