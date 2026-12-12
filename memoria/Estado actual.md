---
tipo: estado
actualizado: 2026-12-12
ultima_sesion: "[[2026-12-10 S11 - Parte 9b verificación antes de exportar]]"
fase: Fase 2 completa en desarrollo; panel parte 7 completa; reportes 9a, 9b y 9c hechos; importación por Excel hecha
---

# Estado actual

## Dónde nos quedamos
- 2026-12-12: el usuario migra a Windows. Todo quedó en GitHub; pasos para restaurar en [[Restaurar en otra computadora]].
- Importación de empleados por Excel (P-022, D-150, D-151) hecha y subida a GitHub: plantilla, análisis por renglón, creación de lugares y horarios avisando, confirmación todo o nada. Revisión independiente aplicada.
- 1748 pruebas pasan; navegador 352 + 959; ruff y `mypy src tests` limpios.
- Demo local en http://localhost:8000 (entrar por /administracion/login/), con la imagen nueva.

## Próximo paso
1. Corregir los antipatrones de las pruebas de navegador (esperas fijas, colores exactos, errores descartados en bloque), ver Pendientes.
2. Resúmenes visuales mensual y semanal en el panel (D-146).

## Espera respuesta o acción del usuario
- Probar la importación con el Excel real de la empresa (en la demo, con datos ficticios o en un entorno seguro).
- Abrir a mano las muestras cifradas en Excel y LibreOffice (contraseña de muestra en la conversación de la sesión S11, datos ficticios).
- Autorización para instalar gitleaks (revisión de secretos en el historial).
- Las llaves `REPORTES_LLAVE` y `SEGUNDO_FACTOR_LLAVE` las genera el usuario para producción.
- Nada es oficial hasta que lo apruebe el jefe.
