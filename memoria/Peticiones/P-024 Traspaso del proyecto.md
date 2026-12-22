---
tipo: peticion
id: P-024
estado: hecha
creada: "2026-12-21"
actualizada: "2026-12-21"
aprobado_jefe: false
---

# P-024: Traspaso del proyecto

## Versión vigente

- El usuario deja el proyecto; lo continuará otra persona.
- El contexto del proyecto y del despliegue debe estar en GitHub, en documentos normales (no depender de Obsidian): `docs/TRASPASO.md` y `docs/DESPLIEGUE.md`.
- **Dos presentaciones** (HTML autocontenido, imprimible a PDF): `docs/presentacion/1 Como usar la app.html` (19 diapositivas, con capturas de datos inventados) y `docs/presentacion/2 Lo que falta y despliegue.html` (21 diapositivas; reemplaza a "Guia de traspaso.html").
- Avance en porcentaje en `docs/TRASPASO.md` y en la presentación 2 (alrededor de 70%, estimación).
- Tres alternativas de despliegue en `docs/DESPLIEGUE.md` 1.1 (D-163).
- `memoria/Para quien continúe.md`: preguntas y recordatorios para el nuevo responsable, que leen los asistentes de IA (`CLAUDE.md`, `AGENTS.md`).
- DevSecOps: integración continua, Dependabot, `CONTRIBUTING.md`, `SECURITY.md`, `docs/DEVSECOPS.md` (D-164).
- Responder si la app está completa: completa en funciones en desarrollo; no lista para usarse (sin desplegar, faltan piezas de producción, pruebas en celulares reales, reglas de la empresa y aprobación del jefe).

## Historial

- **2026-12-21** Petición original: "ya no voy a trabajar en este proyecto, necesito que el contexto de despliegue y el contexto del proyecto esté en GitHub, lo de Obsidian solo lo tenemos en local para que tú no pierdas el contexto, pero requiero que ya lo trabaje otra persona y necesito una guía tipo presentación [...] dime, ¿la app está completa?".
- **2026-12-21** Decisión del usuario: `memoria/` se queda en GitHub, como historial para quien continúe. Pidió además el avance en porcentaje, explicado de forma sencilla.
- **2026-12-21** Ampliación: dos presentaciones (uso y lo que falta con 3 alternativas de despliegue), secciones de memoria para que otra IA pregunte o recuerde, todo como sistema DevSecOps para otro equipo. Antes, el diseño visual (P-021).
- **2026-12-21** README rehecho para personas y asistentes de IA, con mapa de rutas en GitHub, propósito y seguridad; presentaciones también en PDF y en HTML de un solo archivo (D-167).
- **2026-12-21** Hecho: dos presentaciones, avance en porcentaje, tres alternativas de despliegue, nota para el nuevo responsable y DevSecOps (D-163, D-164). Django actualizado a 5.2.20 por vulnerabilidades publicadas.
