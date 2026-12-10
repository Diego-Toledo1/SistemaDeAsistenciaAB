---
tipo: estado
actualizado: 2026-12-10
ultima_sesion: "[[2026-12-10 S11 - Parte 9b verificación antes de exportar]]"
fase: Fase 2 completa en desarrollo; panel parte 7 completa; partes 9a, 9b y 9c (reportes) hechas
---

# Estado actual

## Dónde nos quedamos

- Fases 1 y 2 completas en desarrollo. → [[P-015 Fase 2 celular del puesto]], [[P-016 Alta y contraseña de administradores]]
- Panel: partes 1 a 7 construidas; reportes 9a (vista previa) y 9b (verificación antes de exportar) construidas y en GitHub. → [[P-018 Propuesta de paneles RH y supervisor]], [[P-006 Exportación cifrada Excel y PDF]], [[P-007 Verificación obligatoria antes de exportar]]
- 9b (D-139, D-140): anomalías marcadas por persona, lo revisado en Incidencias cuenta, 60 s contados por el servidor, recorrido del inicio al final, pregunta final y constancia `REPORTE_VERIFICADO` en la bitácora. La huella del contenido detecta cambios; las marcas válidas se conservan.
- 9c (D-143, D-144): Excel y PDF cifrados con AES-256 desde la verificación confirmada; contraseña del mes en que se exporta, guardada cifrada con `REPORTES_LLAVE`; "Mostrar contraseña" para todo administrador, con bitácora. Todo en memoria. ESPECIFICACION 7.2.
- Llave perdida (D-145): 2 reemplazos al mes con la contraseña de entrada del administrador; pasado el límite, con aviso. ESPECIFICACION 7.3.
- 9d (automático y archivo) espera a la empresa.
- Última verificación (2026-12-10):
  - pytest: 1654 pasan.
  - Navegador: celular 352 y panel 913.
  - ruff sin errores; mypy de `src` sin errores.
  - Sin migraciones pendientes.
- Especificación en v0.22. Sin desplegar ni probar en un celular real. Nada aprobado por el jefe.

- Demostración local (2026-12-10): base `asistencia_demo` (120 personas, 45 días de checadas inventadas) servida en 127.0.0.1:8000 por el contenedor `asistencia-demo`. La base de trabajo `asistencia` no se tocó (sus checadas llegan al 2026-12-03).
- Ciberseguridad: 13 skills de terceros en `.claude/skills/` para usarlas como lista de verificación desde ahora y para la pasada final (D-141). → [[P-020 Revisión de ciberseguridad]]

## Próximo paso

1. El usuario abre a mano una muestra cifrada en Excel y en LibreOffice (D-144). Para exportar en local hace falta `REPORTES_LLAVE` en `.env`; la genera el usuario.
2. Lo que siga del plan: 9d espera a la empresa; luego despliegue, pruebas en celular real, P-021 diseño visual y P-020 pasada de ciberseguridad.
3. Despliegue: espera a la empresa. → [[P-010 Infraestructura y acceso privado]]

## Esperando respuesta del usuario o del jefe

- Criterio de la 9c: nombre del archivo exportado.
- Criterios de la 9b (D-140): 10 minutos de inactividad, recorrido del inicio al final, marcas por anomalía, todas las incidencias como anomalías.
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

## Actualización 2026-12-10 (cierre del bloque seguridad y deuda técnica)

- Hechos en local, sin subir a GitHub: 3f351aa (clave del segundo factor cifrada, limpieza, CSP del admin), 26b5df2 (correcciones de la revisión), cea87d1 (deuda técnica, D-149).
- Espera respuesta: autorización para subir esos tres commits; aprobación del plan de importación por Excel (P-022) y de la dependencia para leer xlsx.
- Próximo paso: importación de empleados por Excel (P-022), luego resúmenes visuales mensual y semanal (D-146).
