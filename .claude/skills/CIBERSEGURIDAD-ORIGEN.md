# Skills de ciberseguridad (terceros)

Copiadas el 2026-12-10 del repositorio `mukul975/anthropic-cybersecurity-skills`
(commit 87435c9b130524649ac81fbc06a886d074600ba5, licencia Apache-2.0; cada carpeta conserva su LICENSE).
Solo 13 de 818, las que aplican a esta aplicación Django detrás de VPN. Revisadas antes de copiarlas:
sin instrucciones ocultas ni código ofuscado; los scripts hacen peticiones HTTP al destino indicado,
`docker ps`/`inspect` y `gitleaks`.

Uso en este proyecto: como lista de verificación (revisión de código) y, si se ejecutan sus scripts,
**solo contra el servidor de desarrollo local**, nunca contra el VPS ni producción.
