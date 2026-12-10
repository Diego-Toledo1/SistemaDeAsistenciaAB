---
tipo: estado
actualizado: 2026-12-09
ultima_sesion: "[[2026-12-09 S10 - Parte 9a vista previa de reportes]]"
fase: Fase 2 completa en desarrollo; panel parte 7 completa; parte 9a (vista previa de reportes) en commit local
---

# Estado actual

## Dónde nos quedamos

- Fases 1 y 2 completas en desarrollo. → [[P-015 Fase 2 celular del puesto]], [[P-016 Alta y contraseña de administradores]]
- Panel: partes 1 a 7 construidas; parte 9a (vista previa de reportes) construida. → [[P-018 Propuesta de paneles RH y supervisor]], [[P-006 Exportación cifrada Excel y PDF]]
  - En GitHub hasta Reglas (`5e388a7`).
  - Sin subir, en commits locales: Bitácora y Administradores (`618dc55`), la 9a y el resumen anual de 12 meses. El 2026-12-09 el control de permisos de Claude Code bloqueó el `git push`.
- Parte 9 (D-135): 9a vista previa (hecha), 9b verificación obligatoria, 9c Excel y PDF cifrados con contraseña mensual guardada en el servidor (D-134), 9d automático y archivo (espera a la empresa).
- 9a: sección "Reportes" con empresa, lugar (zona, ciudad o servicio), periodo (diario, semanal, mensual, anual) y fecha. Solo días cerrados; cada día con el puesto que tenía la persona; el anual con la información general de los 12 meses y el detalle por persona y mes (D-136 a D-138).
- Última verificación (2026-12-09, 11 p.m.):
  - pytest: 1587 pasan y 4 fallan. Las 4 dependen del reloj real cerca de la medianoche y fallan igual sin la 9a. → [[Pendientes]]
  - Navegador: celular 352 y panel 891.
  - ruff sin errores; mypy con los 26 errores previos en tres archivos de pruebas.
  - Sin migraciones pendientes.
- Especificación en v0.19. Sin desplegar ni probar en un celular real. Nada aprobado por el jefe.

## Próximo paso

1. Subir `618dc55` y la 9a: el usuario lo hace (`! git push origin main`) o da permiso.
2. Parte 9b: verificación obligatoria antes de exportar (P-007): anomalías con "Revisada" o "Corregir", recorrer hasta el final, 60 s, pregunta final y bitácora.
3. Parte 9c: revisar e instalar `openpyxl`, `msoffcrypto-tool`, `reportlab` y `pypdf`; llave de cifrado de la contraseña en una variable de entorno.
4. Despliegue: espera a la empresa. → [[P-010 Infraestructura y acceso privado]]

## Esperando respuesta del usuario o del jefe

- Reporte anual: ¿se conserva el detalle por persona y por mes debajo de la información general de los 12 meses? (D-138)
- Incidencias: periodo por omisión, las 13 incidencias del filtro y si los días sin calcular deben listarse (D-100).
- Registro manual: salida sin comida, sustitución por una checada posterior y alcance de la lista de personas (D-098).
- Tope de duración de vacaciones y si se bloquea anular en la jornada en curso (D-096).
- Al entrar, mandar directo a `/panel/` (propuesta sin respuesta).
- Turnos de noche o 24 h (D-087). → [[Pendientes]]
- Días festivos: ¿se trabajan? Mientras tanto cuentan como descanso (D-130).
- Criterios de la 7c (D-122), de Horarios (D-125), de Celulares (D-128), de Reglas (D-131), de Bitácora y Administradores (D-133) y de la 9a (D-136), que se pueden cambiar.
- Propuesta: aviso propio para los celulares de un puesto inactivo (hoy piden código). → [[Pendientes]]
- Reglas de negocio y catálogos de la empresa, aprobación del jefe. → [[Pendientes]]

## Reglas de trabajo

- El revisor independiente revisa cada parte antes del commit; la subida requiere autorización.
- Probar también las anomalías mínimas (doble envío, registro distinto, números en lugar de letras, formatos raros), petición del usuario del 2026-12-03.
