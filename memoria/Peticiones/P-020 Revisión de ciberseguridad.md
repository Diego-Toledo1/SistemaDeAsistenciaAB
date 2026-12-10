---
tipo: peticion
id: P-020
estado: definida
creada: "2026-12-10"
actualizada: "2026-12-10"
aprobado_jefe: false
---

# P-020: Revisión de ciberseguridad

## Versión vigente

- 13 skills de ciberseguridad de terceros guardadas en `.claude/skills/` (origen y revisión en `.claude/skills/CIBERSEGURIDAD-ORIGEN.md`).
- **Al final del proyecto**: pasada completa con esas skills para comprobar que la aplicación está bien asegurada (revisión de código y pruebas solo contra el servidor local).
- **Desde ahora**: cada parte nueva se escribe con buena defensa, usando esas skills como lista de verificación cuando apliquen (accesos, IDOR, lógica de negocio, datos sensibles, XSS, SQL, CSRF, cabeceras, Host, redirecciones, Docker, secretos).

## Historial

- **2026-12-10** Petición original: agregar la skill `mukul975/anthropic-cybersecurity-skills` y hacer una pasada de ciberseguridad.
- **2026-12-10** Revisado el repositorio (818 skills, sin contenido malicioso). El usuario aprueba guardar solo 13; la pasada completa queda para el final del proyecto y "tomar una buena defensa desde ahora".
