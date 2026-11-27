---
tipo: sesion
numero: 1
fecha: 2026-11-27
inicio: 2026-11-26
donde: Chat de Claude Desktop
---

# S01: Definición inicial (2026-11-26 a 2026-11-27)

## Qué se hizo

- Análisis del caso y primera ronda de preguntas sobre el sistema.
- Se creó [[ESPECIFICACION]] y se actualizó con tres rondas de respuestas.
- Se discutió la infraestructura: Dell en la oficina → Cloudflare Tunnel → VPN → **VPS Vultr + WireGuard**.
- Se creó la memoria en Obsidian (`memoria/`) y la skill `memoria-obsidian`.
- Se crearon `CLAUDE.md` y `INICIO_CLAUDE_CODE.md` para trabajar desde Claude Code.
- Se decidió que el servidor WireGuard va en el VPS (D-018).
- Se creó la skill `buenas-practicas` (estándares de ingeniería y seguridad) y se enlazó en `CLAUDE.md`.

## Decisiones

D-001 a D-022 en [[Decisiones]] (D-020: regla de comida B; D-021: más de 60 min también es incidencia; D-022: comida sin tolerancia).

## Peticiones tocadas

[[P-001 Registro de entrada, comida y salida]], [[P-002 Identificación del empleado]], [[P-003 Hora de comida obligatoria]], [[P-004 Faltas y retardos]], [[P-005 Dashboard del administrador]], [[P-006 Exportación cifrada Excel y PDF]], [[P-007 Verificación obligatoria antes de exportar]], [[P-008 Reporte mensual automático]], [[P-009 Conservación de documentos]], [[P-010 Infraestructura y acceso privado]], [[P-011 Memoria del proyecto en Obsidian]], [[P-012 Ubicación en el reporte]], [[P-013 Skill de buenas prácticas]]

## Dónde se quedó

Requisitos definidos en borrador. Memoria y skills (`memoria-obsidian`, `buenas-practicas`) listas. No hay código ni repositorio git.

## Qué faltó

- Contratar el VPS en Vultr y conseguir un dominio.
- Probar las skills dentro de Claude Code.

## Próxima sesión

Arrancar en Claude Code con `INICIO_CLAUDE_CODE.md`. Propuesta: Fase 1, estructura del proyecto y modelo de datos.
