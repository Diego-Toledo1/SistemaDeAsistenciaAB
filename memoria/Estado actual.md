---
tipo: estado
actualizado: 2026-12-12
ultima_sesion: "[[2026-12-12 S12 - Respaldo para migrar a Windows]]"
fase: Fase 2 completa en desarrollo; panel parte 7 completa; reportes 9a, 9b y 9c hechos; importación por Excel hecha
---

# Estado actual

## LO PRIMERO EN LA PRÓXIMA SESIÓN (pedido por el usuario el 2026-12-12)

Antes de cualquier otra cosa, decirle al usuario que hay que **comprobar que el entorno esté listo para volver a trabajar**: lo más probable es que ya esté en Windows. No escribir código hasta que esta lista esté completa. Guía: [[Restaurar en otra computadora]].

- [ ] Sistema: ¿Windows con WSL2 (Ubuntu)? ¿El proyecto está clonado dentro de WSL y no en `C:\`?
- [ ] Git: `git status -sb` limpio y al día con `origin/main`; `gh auth status` correcto; `git ls-files --eol | grep -c i/crlf` da 0.
- [ ] Docker Desktop con motor WSL2: `docker compose up` levanta la base y la aplicación.
- [ ] `.env` creado desde `.env.example` con secretos nuevos (o restaurado del respaldo privado).
- [ ] Migraciones aplicadas y datos de prueba sembrados (`sembrar_prueba`); la demo abre en /administracion/login/.
- [ ] Herramientas: Python y entorno virtual, Node y Playwright instalados.
- [ ] Verificación: pytest, ruff, `mypy src tests` y pruebas de navegador pasan (referencia: 1748; 352 + 959).
- [ ] Obsidian abre la carpeta del proyecto como vault y se ve `memoria/`.
- [ ] Memoria personal de Claude restaurada desde `.claude/memoria-claude/` (si no, avisar que faltan las preferencias del usuario).

Cuando todo esté marcado, borrar esta sección y seguir con "Próximo paso".

## Dónde nos quedamos
- 2026-12-12: el usuario migra a Windows. Todo quedó en GitHub; pasos para restaurar en [[Restaurar en otra computadora]].
- Importación de empleados por Excel (P-022, D-150, D-151) hecha y subida a GitHub: plantilla, análisis por renglón, creación de lugares y horarios avisando, confirmación todo o nada. Revisión independiente aplicada.
- 1748 pruebas pasan; navegador 352 + 959; ruff y `mypy src tests` limpios.
- Demo local en http://localhost:8000 (entrar por /administracion/login/), con la imagen nueva.

## Próximo paso
0. Comprobar el entorno (sección de arriba).
1. Corregir los antipatrones de las pruebas de navegador (esperas fijas, colores exactos, errores descartados en bloque), ver Pendientes.
2. Resúmenes visuales mensual y semanal en el panel (D-146).

## Espera respuesta o acción del usuario
- Probar la importación con el Excel real de la empresa (en la demo, con datos ficticios o en un entorno seguro).
- Abrir a mano las muestras cifradas en Excel y LibreOffice (contraseña de muestra en la conversación de la sesión S11, datos ficticios).
- Autorización para instalar gitleaks (revisión de secretos en el historial).
- Las llaves `REPORTES_LLAVE` y `SEGUNDO_FACTOR_LLAVE` las genera el usuario para producción.
- Nada es oficial hasta que lo apruebe el jefe.
