---
tipo: estado
actualizado: 2026-12-09
ultima_sesion: "[[2026-12-09 S09 - Panel parte 7c registrar asistencia]]"
fase: Fase 2 completa en desarrollo; panel parte 7 completa; Bitácora y Administradores en commit local
---

# Estado actual

## Dónde nos quedamos

- Fases 1 y 2 completas en desarrollo. → [[P-015 Fase 2 celular del puesto]], [[P-016 Alta y contraseña de administradores]]
- Panel: partes 1 a 6 y toda la parte 7 construidas. → [[P-018 Propuesta de paneles RH y supervisor]], [[P-019 Quitar falta y falta manual]]
  - En GitHub hasta Reglas (`5e388a7`, subida el 2026-12-09).
  - Bitácora y Administradores (D-132, D-133) terminadas, revisadas y en commit local, sin subir.
- Bitácora: solo lectura, filtros de periodo (7 días por omisión), administrador y tipo; cada renglón en español con enlace a la persona, horario, puesto, reglas o cuenta.
- Administradores: lista con estado, último acceso, app de códigos y respaldos; desactivar con motivo y el código de la app de quien lo hace (no a uno mismo ni al último); la cuenta queda fuera al momento. Reactivar por comando `reactivar_administrador` con contraseña temporal nueva.
- Reglas (D-130, D-131), Celulares (D-127 a D-129) y Horarios (D-124 a D-126) ya en GitHub.
- Base de desarrollo con todas las migraciones aplicadas (2026-12-09).
- Última verificación (2026-12-09):
  - pytest 1536/1536.
  - Navegador: celular 352 y panel 845.
  - ruff sin errores; mypy con los 26 errores previos en tres archivos de pruebas.
  - Sin migraciones pendientes de generar.
- Especificación en v0.18. Sin desplegar ni probar en un celular real. Nada aprobado por el jefe.

## Próximo paso

1. Subir Bitácora y Administradores cuando el usuario lo autorice.
2. Elegir lo siguiente con el usuario: reportes (parte 9, exportación cifrada) o preparar el despliegue.
3. Despliegue (VPS, dominio, HTTPS, archivos estáticos, VPN, registro del proxy D-092): espera a la empresa. → [[P-010 Infraestructura y acceso privado]]

## Esperando respuesta del usuario o del jefe

- Incidencias: periodo por omisión, las 13 incidencias del filtro y si los días sin calcular deben listarse (D-100).
- Registro manual: salida sin comida, sustitución por una checada posterior y alcance de la lista de personas (D-098).
- Tope de duración de vacaciones y si se bloquea anular en la jornada en curso (D-096).
- Al entrar, mandar directo a `/panel/` (propuesta sin respuesta).
- Turnos de noche o 24 h (D-087). → [[Pendientes]]
- Días festivos: ¿se trabajan? Mientras tanto cuentan como descanso (D-130).
- Criterios de la 7c (D-122), de Horarios (D-125), de Celulares (D-128), de Reglas (D-131) y de Bitácora y Administradores (D-133), que se pueden cambiar.
- Propuesta: aviso propio para los celulares de un puesto inactivo (hoy piden código). → [[Pendientes]]
- Reglas de negocio y catálogos de la empresa, aprobación del jefe. → [[Pendientes]]

## Reglas de trabajo

- El revisor independiente revisa cada parte antes del commit; la subida requiere autorización.
- Probar también las anomalías mínimas (doble envío, registro distinto, números en lugar de letras, formatos raros), petición del usuario del 2026-12-03.
