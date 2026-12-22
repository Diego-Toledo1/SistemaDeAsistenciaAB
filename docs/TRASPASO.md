# Traspaso del proyecto: Registro de asistencia A&B

Documento de entrega para la persona que continúa el proyecto. Fecha de corte: **2026-12-21**.

Léelo junto con:

- `docs/presentacion/1 Como usar la app.html`: presentación de uso, con capturas (celular y panel). Para enseñar el sistema a quien lo va a operar.
- `docs/presentacion/2 Lo que falta y despliegue.html`: presentación técnica. Avance en porcentaje, lo que falta, las 3 alternativas de despliegue y cómo se trabaja.
- `docs/DESPLIEGUE.md`: plan de despliegue, alternativas y lista de verificación.
- `docs/DEVSECOPS.md`: integración continua, secretos, mantenimiento y responsabilidades.
- `memoria/Para quien continúe.md`: preguntas abiertas y recordatorios. Los asistentes de IA la leen al empezar cada sesión (`CLAUDE.md`, `AGENTS.md`).

Cada presentación está en HTML (un solo archivo con las imágenes adentro; se abre en el navegador y se avanza con las flechas) y en PDF, en la misma carpeta. Los enlaces para descargarlas están en el `README.md`, sección "Presentaciones para descargar".

---

## 1. Qué es

Sistema web para registrar la asistencia (entrada, salida a comer, regreso y salida) de guardias y personal de limpieza de **A&B Servicios de Seguridad Privada y Limpieza**, y de las empresas hermanas **Shalom** y **Zabdi**.

- Escala: unas 500 personas hoy, más de 1,000 el próximo año, en varios estados de México (varias zonas horarias).
- Dos tipos de usuario:
  - **Empleado:** usa un celular que da la empresa, fijo en su puesto y compartido. Escribe su nombre y oprime un solo botón grande. Es gente mayor, con poca experiencia en tecnología: la interfaz prioriza que no se pueda equivocar.
  - **Administrador** (4 personas): panel web en `/panel/` con usuario, contraseña y segundo factor (app de códigos). Corrige, consulta, verifica y exporta reportes cifrados.
- Acceso **solo por VPN** (WireGuard). Nada queda expuesto a internet.

## 2. Reglas que no se rompen

1. **Nada es oficial hasta que lo apruebe el jefe de la empresa.** "Decidido" en la especificación significa "acordado para avanzar", no aprobado.
2. Las reglas de negocio (tolerancia, días laborales, comida, festivos, dudas por día) son **configurables** desde el panel (sección Reglas, versionadas por fecha de vigencia). No se fijan en el código.
3. **Los registros no se editan ni se borran.** Checadas, correcciones, vacaciones, reglas, historial de puesto y horario y bitácora son de solo inserción: lo impide Django, lo impide un trigger de PostgreSQL y el rol de la app no tiene `UPDATE`/`DELETE`. Una corrección se guarda aparte, con autor, fecha y motivo.
4. **La hora la pone el servidor.** Cada día se calcula en la zona horaria del puesto y cierra a su medianoche.
5. Ningún secreto (contraseñas, llaves de VPN, llaves de la app, credenciales de Vultr o Coolify) entra al código, a la documentación ni a git. Ningún dato real de empleados en desarrollo: solo datos inventados (`sembrar_prueba`).
6. Documentación y comunicación en español. Sin emojis.

## 3. Estado al 2026-12-21

### Avance en porcentaje

Es una **estimación** del trabajo, no una medición exacta. **Avance general: alrededor de 70%.** El sistema ya hace su trabajo, pero todavía no está en ningún servidor y la empresa no ha aprobado sus reglas.

| Parte | Avance | Qué falta, en palabras sencillas |
|---|---|---|
| 1. Lo que la app hace | **90%** | El celular, el panel y los reportes funcionan. Faltan los **turnos de noche, de 12 y de 24 horas** (hoy solo turnos de día) y la foto del empleado. |
| 2. Pruebas automáticas | **100%** | 1850 pruebas pasan. Desde el 2026-12-21, GitHub las corre en cada cambio. |
| 3. Reglas de la empresa | **0% aprobado** | Hay valores provisionales, pero la empresa no ha aprobado nada (turnos, retardos que hacen una falta, festivos, PIN). |
| 4. Preparar el programa para el servidor | **40%** | La seguridad está lista. Faltan el programa que lo mantiene encendido (gunicorn), la entrega de estilos y botones sin modo de desarrollo y los respaldos automáticos. |
| 5. Servidor y VPN | **0%** | No hay VPS contratado ni VPN montada. Las 3 alternativas están escritas para que la empresa elija (`DESPLIEGUE.md`, 1.1). |
| 6. Pruebas en la vida real | **0%** | No se ha probado en un Android real ni con personas mayores. Tampoco se han abierto a mano los reportes cifrados. |
| 7. Datos reales | **0%** | Faltan los lugares reales, logos, plantilla del reporte y aviso de privacidad. |
| 8. Diseño visual del panel | **90%** | Rediseño aprobado por el usuario el 2026-12-21. Faltan los logos reales de cada empresa. |
| 9. Documentación y traspaso | **90%** | Traspaso, despliegue, DevSecOps y dos presentaciones listos. La guía paso a paso (`Guia del sistema.md`) cubre solo las operaciones más recientes. |
| 10. Revisión automática y seguridad del proceso | **60%** | Integración continua, Dependabot y reglas de contribución listas. Falta proteger `main` en GitHub, el monitoreo del servidor y una revisión de seguridad contra un servidor de prueba. |

Lo que más pesa, en orden: (1) los turnos de noche y de 24 horas, que primero decide la empresa; (2) las piezas de producción y el servidor; (3) un piloto en un solo puesto con celulares reales.

### Hecho (en desarrollo, con pruebas)

| Módulo | Qué hace |
|---|---|
| Celular del puesto (PWA) | Activación con código de un solo uso, búsqueda por nombre escrito, botón único que cambia según toca, confirmación con hora, "Tengo una duda", pantallas sin conexión, suspendido y no disponible. Instalable como app. |
| Acceso de administradores | Alta por comando con contraseña temporal, contraseña propia, segundo factor (TOTP) con códigos de respaldo, límites de intentos, recuperación y bitácora. |
| Panel: consulta | Inicio (indicadores del día y atención inmediata), Resúmenes (semana y mes), Empleados, panel del empleado (calendario e historial), Asistencia por día, Incidencias, Mensajes (dudas). |
| Panel: operación | Alta, baja, deshacer baja, cambio de puesto y de horario, corregir fecha de ingreso, vacaciones, corregir o anular checadas, registro manual, marcar y quitar falta, importación de empleados por Excel. |
| Panel: configuración | Horarios, Catálogos (empresas, zonas, ciudades, servicios, puestos), Celulares (generar código, suspender, reactivar, revocar), Reglas, Bitácora, Administradores. |
| Reportes | Vista previa diaria, semanal, mensual y anual por empresa y lugar; verificación obligatoria antes de exportar (recorrido, 60 s, anomalías revisadas); Excel y PDF cifrados con AES-256 y contraseña mensual. |

Calidad (corridas el 2026-12-21): 1850 pruebas de Python pasan; pruebas de navegador con 360 comprobaciones del celular y 1041 del panel, sin fallos; `ruff`, `mypy` y `pip-audit` limpios. La integración continua de GitHub repite todo menos las pruebas de navegador en cada cambio (`docs/DEVSECOPS.md`).

Selector de empresa (2026-12-21, D-161): arriba de todo el panel se elige A&B, Shalom, Zabdi o todas; filtra las pantallas de consulta y la cuenta de mensajes del menú.

### No hecho

**Para salir a producción (bloquea el despliegue):** ver `docs/DESPLIEGUE.md`, sección 3. En resumen: no hay VPS contratado; falta la configuración de producción (servidor WSGI, archivos estáticos, compose de producción), los respaldos, el dominio y el certificado HTTPS, y la prueba en un Android real.

**Reglas de negocio sin respuesta de la empresa** (el sistema funciona con un valor provisional):

- Solo **turnos de día** (un horario no cruza la medianoche) y un solo tipo de jornada de 8 h. Turnos de noche, de 12 o 24 horas y descansos distintos del domingo **no están soportados**. Para guardias esto es probablemente lo más importante por resolver.
- Cuántos retardos equivalen a una falta.
- Días festivos: hoy se capturan en Reglas y cuentan como descanso.
- PIN para el empleado (hoy sin PIN; solo nombre escrito).
- Homónimos: desempate por puesto; si persiste, "Pide ayuda".
- Salida sin haber comido (hoy no se permite).
- Duración máxima de vacaciones (hoy sin tope).
- Datos reales: catálogos (zonas, ciudades, servicios, puestos), logos, razón social y plantilla de los reportes.
- Foto del empleado y aviso de privacidad (no construidos; el aviso es requisito antes de pedir la ubicación a personal real).

**Otros pendientes:**

- Guía funcional `docs/Guia del sistema.md`: tiene "Elegir la empresa" y "Corregir la fecha de ingreso"; faltan las demás operaciones.
- Revisión final de ciberseguridad con las skills de `.claude/skills/` (solo contra un servidor local o de prueba). El escaneo de secretos con gitleaks ya lo corre la integración continua.
- Proteger `main` y transferir el repositorio a la empresa (`docs/DEVSECOPS.md`, 3).
- Abrir a mano un Excel y un PDF cifrados en Excel y LibreOffice.
- Rendimiento: Inicio tarda 1.7 s con 1,000 empleados; Resúmenes se estima en 3.5 s. Si molesta, guardar el resultado unos minutos.

La lista completa y fechada está en `memoria/Pendientes.md`.

## 4. Arquitectura

- **Django 5.2 + PostgreSQL 17**, Python 3.13, dependencias con `uv` (`uv.lock`).
- Sin framework de frontend: plantillas de Django, CSS y JS propios, sin recursos externos (CSP estricta).
- **Docker Compose** en desarrollo; en producción, propuesta: Coolify en un VPS de Vultr.
- Excel con `xlsxwriter` + `msoffcrypto-tool`; PDF con `reportlab` + `pypdf`.

```
src/config/                    configuración (settings base, dev, test), URLs
src/asistencia/dominio/        reglas de negocio en Python puro (sin BD ni HTTP)
src/asistencia/celular/        pantallas del empleado, rutas JSON, PWA (sw.js)
src/asistencia/panel/          panel del administrador (todas las secciones)
src/asistencia/reportes/       armado, verificación y cifrado de reportes
src/asistencia/registros/      checadas, correcciones, vacaciones, dudas
src/asistencia/personal/       empleados, historial de puesto y horario
src/asistencia/catalogos/      empresas, zonas, ciudades, servicios, puestos
src/asistencia/configuracion/  reglas versionadas
src/asistencia/dispositivos/   celulares y códigos de activación
src/asistencia/seguridad/      límites de intentos, segundo factor, comandos de cuentas
src/asistencia/auditoria/      bitácora
src/asistencia/comun/          tablas de solo inserción, IP del cliente
tests/dominio/                 pruebas unitarias (sin base)
tests/integracion/             pruebas con PostgreSQL
tests/navegador/               flujo completo en Chromium (Playwright)
docker/postgres/init/          crea el rol dueño y el rol de la app
```

Rutas: `/celular/` (empleado), `/panel/` (administradores), `DJANGO_ADMIN_RUTA` (admin de Django, solo para entrar; no registra modelos).

Base de datos con tres cuentas: superusuario del contenedor (solo inicializa), **dueño** (migraciones) y **app** (con la que corre Django, mínimo privilegio).

## 5. Dónde está cada cosa

| Documento | Para qué |
|---|---|
| `ESPECIFICACION.md` | Comportamiento vigente del sistema, sección por sección. **Fuente de verdad.** Si cambias el comportamiento, actualízala. |
| `README.md` | Cómo preparar el entorno, comandos, crear y recuperar administradores, incidentes. |
| `docs/DESPLIEGUE.md` | Plan de infraestructura, variables, llaves y lista de verificación para producción. |
| `docs/Guia del sistema.md` | Guía funcional por operación (en construcción). |
| `docs/presentacion/1 Como usar la app.html` | Presentación de uso, con capturas. |
| `docs/presentacion/2 Lo que falta y despliegue.html` | Presentación técnica: avance, pendientes, alternativas de despliegue. |
| `docs/DEVSECOPS.md` | Integración continua, secretos, mantenimiento, responsabilidades. |
| `CONTRIBUTING.md`, `SECURITY.md` | Cómo hacer un cambio; cómo avisar de un problema de seguridad. |
| `.github/` | Integración continua (`workflows/ci.yml`), Dependabot y plantilla de pull request. |
| `memoria/Para quien continúe.md` | Preguntas abiertas y recordatorios para el nuevo responsable. |
| `memoria/` | Historial del proyecto: `Decisiones.md` (D-001 a D-168, por qué es así cada regla), `Peticiones/` (cada requisito con su historial de cambios), `Pendientes.md`, `Sesiones/`. Es un vault de Obsidian, pero son Markdown normales. |
| `diseno/` | Diseño aprobado de las pantallas del empleado. |
| `CLAUDE.md`, `AGENTS.md` y `.claude/skills/` | Instrucciones para asistentes de IA (Claude Code y otros) y skills de Claude Code (buenas prácticas, memoria, revisión de seguridad). |

Para entender **por qué** una regla es como es, busca su número de decisión: `grep -n "D-145" memoria/Decisiones.md`.

## 6. Primer día: levantar el proyecto

Requisitos: Linux o macOS (o WSL), Docker con Compose, [uv](https://docs.astral.sh/uv/), Node.js (solo para las pruebas de navegador).

```bash
git clone https://github.com/Diego-Toledo1/SistemaDeAsistenciaAB.git
cd SistemaDeAsistenciaAB
cp .env.example .env      # cambia todos los "cambia-esto" por valores aleatorios
uv sync

docker compose run --rm manage manage.py migrate
docker compose run --rm manage -m pytest              # todas las pruebas
docker compose run --rm manage manage.py sembrar_prueba --empleados 64 --dias 30
docker compose run --rm manage manage.py crear_administrador <usuario>
docker compose up web                                  # http://127.0.0.1:8000
```

Entra por `http://127.0.0.1:8000/administracion/login/` con el usuario creado, configura la app de códigos y abre `/panel/`. Para probar el celular, genera un código en Panel > Celulares y abre `/celular/` en otra ventana.

Notas:

- `docker restart` no relee el `.env`: hay que recrear el contenedor.
- Para exportar reportes en desarrollo hace falta una `REPORTES_LLAVE` en el `.env` (cómo generarla: `.env.example`).
- Las checadas son de solo inserción: para empezar de cero, usa otra base (`-e DB_NAME=otra`).
- No uses `transaction=True` en pytest-django: el `TRUNCATE` choca con los triggers.
- Pruebas de navegador: `tests/navegador/correr.sh` (necesita Node.js; crea y borra su propia base).
- Antes de subir: las mismas revisiones que la integración continua (`docs/DEVSECOPS.md`, sección 2).

## 7. Forma de trabajo que se ha seguido

1. Cada requisito nuevo se anota como petición y cada acuerdo como decisión (`memoria/`).
2. Antes de programar una operación, se escribe su sección en `docs/Guia del sistema.md` (para qué, cómo, lógica, qué bloquea, qué registra).
3. Se programa con pruebas, incluyendo anomalías de captura: doble envío, números en lugar de letras, formatos raros, registros que no corresponden.
4. Pruebas de navegador sin esperas fijas, que comprueban la intención (no valores exactos de color) y sin descartar errores en bloque.
5. Revisión independiente del cambio y commit pequeño con su número de decisión. Desde el 2026-12-21, además, la integración continua en verde (`CONTRIBUTING.md`).
6. Se le muestra al usuario en la demo y se espera su visto bueno; las reglas quedan provisionales hasta el jefe.
