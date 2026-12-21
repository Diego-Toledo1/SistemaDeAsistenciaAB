---
tipo: estado
actualizado: 2026-12-21
ultima_sesion: "[[2026-12-21 S14 - Traspaso del proyecto]]"
fase: Fase 2 completa en desarrollo; panel parte 7 completa; reportes 9a, 9b y 9c hechos; importación por Excel hecha; Resúmenes hechos
---

# Estado actual

## Dónde nos quedamos
- **2026-12-21: traspaso.** El usuario deja el proyecto; lo continúa otra persona (P-024, D-159). Punto de entrada: `docs/TRASPASO.md`, `docs/DESPLIEGUE.md` y `docs/presentacion/Guia de traspaso.html`, en GitHub. 1821 pruebas de Python pasan ese día.
- 2026-12-14: al final el usuario **no migró a Windows**; se sigue trabajando en Linux (Omarchy). La guía [[Restaurar en otra computadora]] y el `.gitattributes` se conservan por si acaso.
- 2026-12-14: pruebas de navegador sin esperas fijas, sin colores exactos y sin descartar errores en bloque; dos corridas seguidas con 360 + 960 y 0 fallos. En GitHub.
- 2026-12-14: el usuario revisó el panel en la demo (le gusta) y confirmó la plantilla de importación (D-152). El usuario generó una `REPORTES_LLAVE` solo de desarrollo en su `.env` local y se recreó la demo: ya se puede exportar. Ojo: `docker restart` no relee el `.env`, hay que recrear el contenedor.
- Importación de empleados por Excel (P-022, D-150, D-151) hecha y subida a GitHub: plantilla, análisis por renglón, creación de lugares y horarios avisando, confirmación todo o nada. Revisión independiente aplicada.
- 2026-12-14: Resúmenes de la semana y del mes programados (P-008, D-153, ESPECIFICACION 7.4); el usuario los acepta de forma provisional, el diseño visual queda para el final (D-154). Texto de Reportes corregido. En GitHub.
- 2026-12-14: **corregir la fecha de ingreso** desde el panel programado (D-155): hacia atrás extiende puesto y horario de su ingreso; hacia adelante bloqueado si hay registros antes. Migración `personal 0006` aplicada en la demo. En GitHub (commit d311e80).
- 2026-12-14: empezó la **guía del sistema** (P-023, D-156) en `docs/Guia del sistema.md`: índice, captura final y lógica de cada operación; cada operación nueva escribe su sección antes de programarse.
- 2026-12-14: regla cambiada por el usuario (D-157): los días agregados al mover el ingreso hacia atrás cuentan como "Asistencia por corrección de ingreso" (asistencia completa según horario, comida normal, sin crear checadas). Migración `personal 0007` aplicada en la demo. En GitHub. La corrección que el usuario hizo en la demo antes del cambio (persona 76) no guarda la fecha anterior: para verla bien, rehacerla.
- 2026-12-17: presentación sencilla del celular para enseñarla (12 diapositivas con capturas y notas para quien presenta), como artifact privado del usuario: https://claude.ai/artifact/54W1eUpnDvtkb3SajCUWoH. Capturas en `~/Capturas celular A&B/` (fuera del repo, datos ficticios).
- 1821 pruebas pasan; navegador 360 + 1037 (2026-12-14); ruff y `mypy src tests` limpios.
- Demo local en http://localhost:8000 (entrar por /administracion/login/), base **`asistencia_demo`** (usuarios `diego` y `demo`, 121 empleados ficticios). Recrearla siempre con: `docker rm -f asistencia-demo && docker compose run -d --name asistencia-demo -p 127.0.0.1:8000:8000 -e DB_NAME=asistencia_demo web`. Sin `-e DB_NAME` se conecta a la base de desarrollo `asistencia` (otro usuario, `admin_diego`).

## Próximo paso
0. Para quien continúe: leer `docs/TRASPASO.md`. Orden sugerido: reglas de turnos con la empresa, piezas de producción (DESPLIEGUE sección 3), VPS de prueba, piloto en un puesto.
1. Pendiente de elegir con el usuario. Candidatos en [[Pendientes]]: criterios por revisar (Resúmenes, 7c, 9b, Horarios, Celulares), prueba de la 404 con DEBUG=False. Al final: completar la guía con las operaciones que ya existían.
2. Diseño visual (gráficas, distribución, colores) al final del proyecto (D-142, D-154).

## Espera respuesta o acción del usuario
- Confirmar qué fecha de ingreso llevará cada persona en la importación real (ver Pendientes).
- Probar la importación con el Excel real de la empresa (en la demo, con datos ficticios o en un entorno seguro).
- Abrir a mano las muestras cifradas en Excel y LibreOffice (contraseña de muestra en la conversación de la sesión S11, datos ficticios).
- Autorización para instalar gitleaks (revisión de secretos en el historial).
- Las llaves `REPORTES_LLAVE` y `SEGUNDO_FACTOR_LLAVE` las genera el usuario para producción.
- Nada es oficial hasta que lo apruebe el jefe.
