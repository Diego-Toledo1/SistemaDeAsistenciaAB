---
tipo: manual
creado: 2026-11-30
actualizado: 2026-11-30
---

# Manual de skills del dashboard

Petición del usuario (2026-11-30): **todo trabajo en el dashboard del administrador usa estas cinco skills como manual** (D-047). Relacionada: [[P-005 Dashboard del administrador]].

## Regla previa

**No escribir código del panel sin avisar antes al usuario y recibir sus indicaciones exactas (D-056).** El aviso incluye el contenido completo propuesto (D-050).

## Skills, en orden de uso

| Etapa | Skill | Para qué |
|---|---|---|
| 1. Arquitectura | `senior-architect` | Decidir la estructura antes de programar |
| 2. Diseño visual | `frontend-design` | Dirección visual, tipografía, color y textos |
| 3. Construcción | `senior-frontend` | Componentes, estados, accesibilidad y verificación en navegador |
| 4. Revisión de código | `code-reviewer` | Revisar el diff y verificar cada hallazgo |
| 5. Seguridad | `vulnerability-scanner` | Buscar vulnerabilidades explotables, en solo lectura |

Están en `.claude/skills/` del proyecto. Se cargan por su nombre al empezar cada etapa.

## Precedencia

1. `CLAUDE.md`, `buenas-practicas` y `ESPECIFICACION.md` mandan sobre estas skills.
2. Reglas que no se negocian: blanco y grises suaves con modo claro y oscuro (D-069), español, sin emojis (D-042), accesible solo por VPN, sin recursos externos (fuentes o scripts de internet), dependencias nuevas solo con aprobación.
3. El stack es Django con plantillas. Lo que indiquen sobre React, Next.js, Node, Kubernetes o `npm install` no aplica.

## Procedencia y revisión

- Instaladas con `claude-code-templates@1.33.1` (repositorio `davila7/claude-code-templates`, rama `main`, 2026-11-30), con la telemetría desactivada y sin scripts de instalación.
- Se leyeron antes de copiarlas: sin instrucciones ocultas, caracteres invisibles ni acceso de red oculto. Se les quitaron los emojis; es el único cambio.
- Si se actualizan, se revisan otra vez antes de usarlas.

## Limitaciones conocidas

- `senior-architect` es una plantilla sin contenido real: sus referencias son textos de relleno y sus tres scripts siempre responden "success" con 0 hallazgos. **No usar su resultado como evidencia.**
- El verificador de `senior-frontend` usa Playwright 1.65.1, instalado solo para desarrollo (`package.json`, D-053). En una computadora nueva: `npm ci --ignore-scripts` y `npx playwright install chromium-headless-shell`. Se apunta únicamente a servidores locales.
