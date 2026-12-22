---
tipo: estado
actualizado: 2026-12-21
ultima_sesion: "[[2026-12-21 S14 - Traspaso del proyecto]]"
fase: Funciones completas en desarrollo, sin desplegar; traspaso a un nuevo responsable hecho
---

# Estado actual

## Dónde nos quedamos
- **2026-12-21: traspaso terminado** (P-024, D-159 a D-164). El usuario deja el proyecto; lo continúa otra persona. Todo en GitHub:
  - Punto de entrada `docs/TRASPASO.md` (con avance en porcentaje: alrededor de 70%, estimación).
  - Presentaciones `docs/presentacion/1 Como usar la app.html` y `docs/presentacion/2 Lo que falta y despliegue.html`.
  - `docs/DESPLIEGUE.md` con tres alternativas (A Coolify, B Compose en el repositorio, C VPN administrada; Claude recomienda B, por aprobar).
  - `docs/DEVSECOPS.md`, `CONTRIBUTING.md`, `SECURITY.md`, `AGENTS.md`, integración continua en `.github/`.
  - [[Para quien continúe]]: 21 preguntas y recordatorios para el nuevo responsable.
- 2026-12-21: diseño visual del panel aprobado (D-162) y selector de empresa en la barra de arriba (D-161).
- 2026-12-21: Django 5.2.19 -> 5.2.20 por 7 vulnerabilidades publicadas (D-164). 1850 pruebas de Python pasan; navegador 360 + 1041 sin fallos; ruff, mypy y pip-audit limpios.
- Demo local en http://localhost:8000 (base `asistencia_demo`). Recrearla con: `docker rm -f asistencia-demo && docker compose run -d --name asistencia-demo -p 127.0.0.1:8000:8000 -e DB_NAME=asistencia_demo web`. `docker restart` no relee el `.env`.

- 2026-12-21 (cierre): README rehecho (D-167); presentaciones en PDF y HTML; GitHub con alertas de Dependabot y acciones restringidas, `main` sin proteger por el plan gratuito (D-168). Integración continua en verde. La alternativa B de despliegue **no está construida**, solo documentada.

## Próximo paso
1. Nuevo responsable: leer `docs/TRASPASO.md` y responder las preguntas de [[Para quien continúe]] (el asistente las hace, tres por sesión).
2. Revisar las propuestas de Dependabot que lleguen (pull requests) con la integración continua en verde. La primera corrida de la integración continua (2026-12-21) quedó en verde.
3. Con la empresa: turnos de noche y de 24 horas, reglas pendientes y la alternativa de despliegue.
4. Piezas de producción (`DESPLIEGUE.md`, sección 3), VPS de prueba, revisión de seguridad, piloto en un puesto.

## Espera respuesta o acción
- Decidir si se construye la alternativa B (compose de producción y scripts, probados en local) o se espera a que la empresa elija.
- GitHub Pro o una organización de pago para proteger `main`.
- Las preguntas Q-01 a Q-21 de [[Para quien continúe]].
- Proteger `main` y transferir el repositorio a la empresa (`docs/DEVSECOPS.md`, 3).
- Las llaves `REPORTES_LLAVE` y `SEGUNDO_FACTOR_LLAVE` de producción las genera quien opere el servidor.
- Nada es oficial hasta que lo apruebe el jefe.
