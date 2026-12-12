---
name: pruebas-sin-antipatrones
description: "Reglas del usuario para pruebas E2E y de integración (sin esperas fijas, intención y no valores, no descartar errores, deterministas)"
metadata:
  node_type: memory
  type: feedback
  originSessionId: fe5fe7fe-e01f-4f70-afb9-d17da7943a14
  modified: 2026-12-11T00:14:42.458Z
---

En pruebas E2E (Playwright) y de integración:
- Nada de esperas fijas (`waitForTimeout`, `sleep`): esperar una condición (elemento visible, `waitForURL`, fin de petición, `getAnimations()` vacío). Animaciones que estorban en capturas: desactivarlas en modo prueba (`prefers-reduced-motion`/CSS).
- Comprobar intención, no valores exactos de diseño (nada de `rgb(25, 27, 31)` literal): que el oscuro difiere del claro, contraste suficiente, o que sale de la variable CSS del tema.
- Nunca descartar errores capturados en bloque (`errores.length = previos`): filtrar solo el esperado con patrón específico y comentario; mejor evitarlo (probar con DEBUG=False).
- Prueba no determinista = bug de la prueba: se corrige, no se reintenta.
- Señalar estos antipatrones al escribir o revisar pruebas, aunque no se pida.

**Why:** el usuario quiere pruebas que solo fallen cuando algo está mal, no por cambios de diseño o por tiempos.
**How to apply:** al tocar `tests/navegador/*.cjs` o cualquier prueba; relacionado con [[probar-anomalias-minimas]].
