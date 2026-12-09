---
tipo: estado
actualizado: 2026-12-09
ultima_sesion: "[[2026-12-09 S09 - Panel parte 7c registrar asistencia]]"
fase: Fase 2 completa en desarrollo; panel, partes 1 a 7b2 en GitHub; 7c en commit local
---

# Estado actual

## Dónde nos quedamos

- Fases 1 y 2 completas en desarrollo. → [[P-015 Fase 2 celular del puesto]], [[P-016 Alta y contraseña de administradores]]
- Panel, partes 1 a 6 y 7a, 7b1 y 7b2 en GitHub (7b2: `21c1a15`, subida el 2026-12-09). → [[P-018 Propuesta de paneles RH y supervisor]]
- Parte 7c (Registrar asistencia, marcar, quitar y deshacer falta; D-121 a D-123) terminada, revisada y en commit local. → [[P-019 Quitar falta y falta manual]]
  - Asistencia con "Qué dice el sistema", filtro "Sin registrar" y botones por persona; los mismos botones por día en el historial de la persona.
  - Falta marcada: el día queda solo como falta. Falta quitada: deja de contar. Las dos se deshacen con motivo.
  - Se guarda en el historial de la persona (solo inserción) y en la bitácora sin motivo; sale en una lista aparte de "Cambios recientes".
- Última verificación (2026-12-09):
  - pytest 1351/1351.
  - Navegador: celular 352 y panel 530.
  - ruff sin errores.
  - mypy con los 26 errores previos en tres archivos de pruebas.
  - Sin migraciones pendientes de generar.
- Especificación en v0.14. Sin desplegar ni probar en un celular real. Nada aprobado por el jefe.
- La base de desarrollo no tiene aplicadas estas migraciones: `registros.0004` a `0007`, `catalogos.0003`, `configuracion.0004`, `personal.0003` ni `personal.0004`. Hay que correr `migrate` antes de verla en vivo.

## Próximo paso

1. Subir la 7c cuando el usuario lo autorice.
2. Siguiente parte (orden D-116): Horarios; después Celulares, Reglas, Bitácora y Administradores.
3. Despliegue (VPS, dominio, HTTPS, archivos estáticos, VPN, registro del proxy D-092): espera a la empresa. → [[P-010 Infraestructura y acceso privado]]

## Esperando respuesta del usuario o del jefe

- Incidencias: periodo por omisión, las 13 incidencias del filtro y si los días sin calcular deben listarse (D-100).
- Registro manual: salida sin comida, sustitución por una checada posterior y alcance de la lista de personas (D-098).
- Tope de duración de vacaciones y si se bloquea anular en la jornada en curso (D-096).
- Al entrar, mandar directo a `/panel/` (propuesta sin respuesta).
- Turnos de noche o 24 h (D-087). → [[Pendientes]]
- Criterios de la 7c (D-122), que se pueden cambiar.
- Reglas de negocio y catálogos de la empresa, aprobación del jefe. → [[Pendientes]]

## Reglas de trabajo

- El revisor independiente revisa cada parte antes del commit; la subida requiere autorización.
- Probar también las anomalías mínimas (doble envío, registro distinto, números en lugar de letras, formatos raros), petición del usuario del 2026-12-03.
