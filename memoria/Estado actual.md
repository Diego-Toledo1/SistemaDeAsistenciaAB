---
tipo: estado
actualizado: 2026-12-14
ultima_sesion: "[[2026-12-14 S13 - Pruebas de navegador sin antipatrones]]"
fase: Fase 2 completa en desarrollo; panel parte 7 completa; reportes 9a, 9b y 9c hechos; importación por Excel hecha
---

# Estado actual

## Dónde nos quedamos
- 2026-12-14: al final el usuario **no migró a Windows**; se sigue trabajando en Linux (Omarchy). La guía [[Restaurar en otra computadora]] y el `.gitattributes` se conservan por si acaso.
- 2026-12-14: pruebas de navegador sin esperas fijas, sin colores exactos y sin descartar errores en bloque; dos corridas seguidas con 360 + 960 y 0 fallos. En GitHub.
- 2026-12-14: el usuario revisó el panel en la demo (le gusta) y confirmó la plantilla de importación (D-152). No puede exportar en la demo porque el `.env` local no tiene `REPORTES_LLAVE`.
- Importación de empleados por Excel (P-022, D-150, D-151) hecha y subida a GitHub: plantilla, análisis por renglón, creación de lugares y horarios avisando, confirmación todo o nada. Revisión independiente aplicada.
- 1748 pruebas pasan (2026-12-12); navegador 360 + 960 (2026-12-14); ruff y `mypy src tests` limpios.
- Demo local en http://localhost:8000 (entrar por /administracion/login/), con la imagen nueva.

## Próximo paso
1. Resúmenes visuales mensual y semanal en el panel (D-146).

## Espera respuesta o acción del usuario
- Para exportar en la demo: poner una `REPORTES_LLAVE` de desarrollo en el `.env` local (la genera el usuario o la genera Claude sin mostrarla) y reiniciar la demo.
- Probar la importación con el Excel real de la empresa (en la demo, con datos ficticios o en un entorno seguro).
- Abrir a mano las muestras cifradas en Excel y LibreOffice (contraseña de muestra en la conversación de la sesión S11, datos ficticios).
- Autorización para instalar gitleaks (revisión de secretos en el historial).
- Las llaves `REPORTES_LLAVE` y `SEGUNDO_FACTOR_LLAVE` las genera el usuario para producción.
- Nada es oficial hasta que lo apruebe el jefe.
