# Traspaso del proyecto: Registro de asistencia A&B

Documento de entrega para la persona que continúa el proyecto. Fecha de corte: **2026-12-21**.

Léelo junto con la presentación `docs/presentacion/Guia de traspaso.html` (ábrela en el navegador; flechas para avanzar) y con el plan de despliegue `docs/DESPLIEGUE.md`.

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

### Hecho (en desarrollo, con pruebas)

| Módulo | Qué hace |
|---|---|
| Celular del puesto (PWA) | Activación con código de un solo uso, búsqueda por nombre escrito, botón único que cambia según toca, confirmación con hora, "Tengo una duda", pantallas sin conexión, suspendido y no disponible. Instalable como app. |
| Acceso de administradores | Alta por comando con contraseña temporal, contraseña propia, segundo factor (TOTP) con códigos de respaldo, límites de intentos, recuperación y bitácora. |
| Panel: consulta | Inicio (indicadores del día y atención inmediata), Resúmenes (semana y mes), Empleados, panel del empleado (calendario e historial), Asistencia por día, Incidencias, Mensajes (dudas). |
| Panel: operación | Alta, baja, deshacer baja, cambio de puesto y de horario, corregir fecha de ingreso, vacaciones, corregir o anular checadas, registro manual, marcar y quitar falta, importación de empleados por Excel. |
| Panel: configuración | Horarios, Catálogos (empresas, zonas, ciudades, servicios, puestos), Celulares (generar código, suspender, reactivar, revocar), Reglas, Bitácora, Administradores. |
| Reportes | Vista previa diaria, semanal, mensual y anual por empresa y lugar; verificación obligatoria antes de exportar (recorrido, 60 s, anomalías revisadas); Excel y PDF cifrados con AES-256 y contraseña mensual. |

Calidad: 1821 pruebas de Python pasan (corridas el 2026-12-21). Última corrida registrada de las pruebas de navegador (2026-12-14): 360 + 1037 comprobaciones sin fallos; `ruff` y `mypy` limpios en esa fecha. Ver la sección 6 para volver a correrlas.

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

- Diseño visual del panel (colores, gráficas, distribución): el usuario pidió mejorarlo; hay un diagnóstico presentado, sin aprobar (P-021).
- Guía funcional `docs/Guia del sistema.md`: solo tiene la sección "Corregir la fecha de ingreso"; faltan las demás operaciones.
- Revisión final de ciberseguridad con las skills de `.claude/skills/` (solo contra el servidor local) y escaneo de secretos con gitleaks.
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
| `docs/presentacion/Guia de traspaso.html` | Presentación de traspaso. |
| `memoria/` | Historial del proyecto: `Decisiones.md` (D-001 a D-158, por qué es así cada regla), `Peticiones/` (cada requisito con su historial de cambios), `Pendientes.md`, `Sesiones/`. Es un vault de Obsidian, pero son Markdown normales. |
| `diseno/` | Diseño aprobado de las pantallas del empleado. |
| `CLAUDE.md` y `.claude/skills/` | Instrucciones y skills para trabajar con Claude Code en este repositorio (buenas prácticas, memoria, revisión de seguridad). |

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

## 7. Forma de trabajo que se ha seguido

1. Cada requisito nuevo se anota como petición y cada acuerdo como decisión (`memoria/`).
2. Antes de programar una operación, se escribe su sección en `docs/Guia del sistema.md` (para qué, cómo, lógica, qué bloquea, qué registra).
3. Se programa con pruebas, incluyendo anomalías de captura: doble envío, números en lugar de letras, formatos raros, registros que no corresponden.
4. Pruebas de navegador sin esperas fijas, que comprueban la intención (no valores exactos de color) y sin descartar errores en bloque.
5. Revisión independiente del cambio y commit pequeño con su número de decisión.
6. Se le muestra al usuario en la demo y se espera su visto bueno; las reglas quedan provisionales hasta el jefe.
