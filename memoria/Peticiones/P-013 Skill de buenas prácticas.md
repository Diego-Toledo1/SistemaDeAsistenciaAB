---
tipo: peticion
id: P-013
estado: hecha
creada: 2026-11-27
actualizada: 2026-11-27
aprobado_jefe: false
---

# P-013: Skill de buenas prácticas de ingeniería y seguridad

## Versión vigente

- Skill `buenas-practicas` en `.claude/skills/buenas-practicas/`:
  - `SKILL.md`: rol de ingeniero senior, principios, flujo de trabajo, resumen de código seguro, pruebas, dependencias, seguridad operativa de Claude Code, definición de terminado, formato de reporte y referencias oficiales (OWASP ASVS, Cheat Sheets, NIST SSDF).
  - `references/seguridad.md`: detalle de autenticación, autorización, validación, inyección, secretos, web, base de datos y logs, con equivalentes en Django.
  - `references/controles-ab.md`: controles propios del sistema (registros inmutables, celular como credencial, identificación por nombre, AES-256 y contraseña mensual, zonas horarias, reglas configurables, conservación, datos personales, red solo por VPN).
- Las reglas que no se pueden saltar están también en `CLAUDE.md`, para que apliquen aunque la skill no se cargue.

## Historial

- **2026-11-27** Petición original: construir una skill de buenas prácticas a partir de un documento "CLAUDE.md — Software Engineering & Security Standards" (roles, principios, flujo, código seguro, pruebas, dependencias, logs, permisos de Claude Code, definición de terminado, referencias). Se tradujo al español y se adaptó al proyecto.
