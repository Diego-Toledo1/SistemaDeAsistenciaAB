# Registro de asistencia A&B

[![Revisión](https://github.com/Diego-Toledo1/SistemaDeAsistenciaAB/actions/workflows/ci.yml/badge.svg)](https://github.com/Diego-Toledo1/SistemaDeAsistenciaAB/actions/workflows/ci.yml)

Sistema web para registrar la asistencia de los guardias y del personal de limpieza de **A&B Servicios de Seguridad Privada y Limpieza** y de sus empresas hermanas **Shalom** y **Zabdi**.

> **Estado al 2026-12-21:** el celular, el panel y los reportes funcionan **en desarrollo, con datos inventados**. **Todavía no está instalado en ningún servidor**, y la empresa no ha aprobado sus reglas. Avance estimado: alrededor de 70%. El detalle está en [`docs/TRASPASO.md`](docs/TRASPASO.md#3-estado-al-2026-12-21).

---

## Contenido

1. [Para qué sirve](#para-qué-sirve)
2. [Empieza aquí](#empieza-aquí)
3. [Presentaciones para descargar](#presentaciones-para-descargar)
4. [Dónde está cada cosa](#dónde-está-cada-cosa)
5. [Seguridad](#seguridad)
6. [Levantar el proyecto en tu computadora](#levantar-el-proyecto-en-tu-computadora)
7. [Comandos](#comandos)
8. [Reglas de diseño](#reglas-de-diseño)
9. [Operación: celulares y administradores](#operación-celulares-y-administradores)
10. [Para asistentes de IA](#para-asistentes-de-ia)

---

## Para qué sirve

Registra la **entrada, la salida a comer, el regreso y la salida** de cada persona, y entrega a la empresa **reportes mensuales confiables y cifrados**.

- **Para el personal (guardias y limpieza):** en cada puesto hay un celular de la empresa. La persona escribe su nombre y oprime **un solo botón grande**, que cambia según lo que le toca. Casi todo el personal es gente mayor, así que la pantalla está hecha para que nadie se equivoque.
- **Para los 4 administradores:** un panel web en `/panel/` para ver quién llegó, corregir errores sin borrar nada, preparar celulares, cambiar reglas y exportar reportes cifrados. Arriba se elige la empresa: A&B, Shalom, Zabdi o todas.
- **Escala:** unas 500 personas hoy, más de 1,000 el próximo año, en varios estados de México con distintas zonas horarias.
- **Principios:**
  - Los registros **no se editan ni se borran**: una corrección se guarda aparte, con autor y motivo.
  - **La hora la pone el servidor**, no el celular.
  - Las reglas (tolerancia, días laborales, comida, festivos) son **configurables**.
  - **Nada es oficial hasta que lo apruebe la dirección de la empresa.**

## Empieza aquí

| Si eres... | Lee primero |
|---|---|
| **La persona que continúa el proyecto** | [`docs/TRASPASO.md`](docs/TRASPASO.md) y luego las dos [presentaciones](#presentaciones-para-descargar) |
| **Quien va a usar el panel** | [Presentación 1: cómo usar la app](#presentaciones-para-descargar) y [`docs/Guia del sistema.md`](docs/Guia%20del%20sistema.md) |
| **Quien va a instalar el servidor** | [`docs/DESPLIEGUE.md`](docs/DESPLIEGUE.md): 3 alternativas y la lista de verificación |
| **Quien va a cambiar el código** | [`CONTRIBUTING.md`](CONTRIBUTING.md) y [`docs/DEVSECOPS.md`](docs/DEVSECOPS.md) |
| **La dirección de la empresa** | [Presentación 2: lo que falta](#presentaciones-para-descargar) y las preguntas de [`memoria/Para quien continúe.md`](memoria/Para%20quien%20contin%C3%BAe.md) |
| **Un asistente de IA** | [`AGENTS.md`](AGENTS.md) (o [`CLAUDE.md`](CLAUDE.md) si eres Claude Code) |

## Presentaciones para descargar

Cada presentación está en **PDF** (para leer o imprimir) y en **HTML** (para proyectar, se avanza con las flechas). El HTML es un solo archivo con todo adentro: se descarga y se abre en cualquier navegador, sin internet.

| Presentación | Para quién | PDF | HTML |
|---|---|---|---|
| **1. Cómo usar la app** (19 diapositivas, con capturas) | Administradores y quien enseñe el sistema | [Descargar PDF](docs/presentacion/1%20Como%20usar%20la%20app.pdf?raw=true) | [Descargar HTML](docs/presentacion/1%20Como%20usar%20la%20app.html?raw=true) |
| **2. Lo que falta y cómo desplegarlo** (21 diapositivas) | Equipo técnico y dirección | [Descargar PDF](docs/presentacion/2%20Lo%20que%20falta%20y%20despliegue.pdf?raw=true) | [Descargar HTML](docs/presentacion/2%20Lo%20que%20falta%20y%20despliegue.html?raw=true) |

Si un enlace abre la vista de GitHub en lugar de descargar, usa el botón **"Download raw file"** de esa página. Las capturas usan solo datos inventados.

## Dónde está cada cosa

### Documentos

| Archivo | Qué tiene |
|---|---|
| [`README.md`](README.md) | Esta página: propósito, mapa, seguridad, cómo empezar y operación |
| [`ESPECIFICACION.md`](ESPECIFICACION.md) | **Fuente de verdad:** el comportamiento vigente del sistema, sección por sección |
| [`docs/TRASPASO.md`](docs/TRASPASO.md) | Punto de entrada del proyecto: qué es, estado, **avance en porcentaje**, arquitectura, primer día |
| [`docs/DESPLIEGUE.md`](docs/DESPLIEGUE.md) | Plan del servidor, [**3 alternativas de despliegue**](docs/DESPLIEGUE.md#11-tres-alternativas-para-el-despliegue-oficial), variables, lista de verificación |
| [`docs/DEVSECOPS.md`](docs/DEVSECOPS.md) | Revisiones automáticas, secretos, mantenimiento, responsables |
| [`docs/Guia del sistema.md`](docs/Guia%20del%20sistema.md) | Guía de cada operación del panel: para qué, cómo, lógica, qué bloquea, qué registra |
| [`docs/presentacion/`](docs/presentacion) | Las dos presentaciones, en PDF y HTML |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Cómo hacer un cambio: antes, durante y antes de unir |
| [`SECURITY.md`](SECURITY.md) | Cómo avisar de un problema de seguridad y qué hacer ante un incidente |
| [`AGENTS.md`](AGENTS.md), [`CLAUDE.md`](CLAUDE.md) | Instrucciones para asistentes de IA |
| [`.env.example`](.env.example) | Todas las variables de configuración, explicadas y sin valores |

### Memoria del proyecto (historial de decisiones)

La carpeta [`memoria/`](memoria) guarda cómo y por qué se decidió cada cosa. Son archivos Markdown normales; también se pueden abrir como bóveda de Obsidian.

| Archivo | Qué tiene |
|---|---|
| [`memoria/Para quien continúe.md`](memoria/Para%20quien%20contin%C3%BAe.md) | **21 preguntas abiertas** y recordatorios para el nuevo responsable |
| [`memoria/Estado actual.md`](memoria/Estado%20actual.md) | Dónde se quedó el trabajo y qué sigue |
| [`memoria/Pendientes.md`](memoria/Pendientes.md) | Lista fechada de lo abierto |
| [`memoria/Decisiones.md`](memoria/Decisiones.md) | Decisiones D-001 a D-168, con su motivo. Busca una: `grep -n "D-161" memoria/Decisiones.md` |
| [`memoria/Peticiones/`](memoria/Peticiones) | Cada requisito con el historial de cómo cambió |
| [`memoria/Sesiones/`](memoria/Sesiones) | Bitácora de cada sesión de trabajo |
| [`memoria/Contexto.md`](memoria/Contexto.md) | Personas, principios, infraestructura |

### Código

| Ruta | Qué tiene |
|---|---|
| [`src/config/`](src/config) | Configuración de Django (`base` segura para producción, `dev`, `test`) y rutas |
| [`src/asistencia/dominio/`](src/asistencia/dominio) | Reglas de negocio en Python puro (retardos, faltas, comida, periodos), sin base de datos |
| [`src/asistencia/celular/`](src/asistencia/celular) | Pantallas del empleado y app instalable (PWA) |
| [`src/asistencia/panel/`](src/asistencia/panel) | Panel de los administradores, todas sus secciones. El selector de empresa está en [`empresa.py`](src/asistencia/panel/empresa.py) |
| [`src/asistencia/reportes/`](src/asistencia/reportes) | Armado, verificación y cifrado de los reportes (Excel y PDF) |
| [`src/asistencia/registros/`](src/asistencia/registros) | Checadas, correcciones, vacaciones, dudas |
| [`src/asistencia/personal/`](src/asistencia/personal) | Empleados e historial de puesto y horario |
| [`src/asistencia/catalogos/`](src/asistencia/catalogos) | Empresas, zonas, ciudades, servicios y puestos |
| [`src/asistencia/configuracion/`](src/asistencia/configuracion) | Reglas versionadas por fecha |
| [`src/asistencia/dispositivos/`](src/asistencia/dispositivos) | Celulares y códigos de activación |
| [`src/asistencia/seguridad/`](src/asistencia/seguridad) | Límites de intentos, segundo factor, comandos de cuentas |
| [`src/asistencia/auditoria/`](src/asistencia/auditoria) | Bitácora |
| [`src/asistencia/comun/`](src/asistencia/comun) | Tablas de solo inserción, IP del cliente |
| [`tests/dominio/`](tests/dominio) | Pruebas de las reglas, sin base de datos |
| [`tests/integracion/`](tests/integracion) | Pruebas con PostgreSQL real |
| [`tests/navegador/`](tests/navegador) | Pruebas del celular y del panel en Chromium (Playwright) |
| [`docker/postgres/init/`](docker/postgres/init) | Crea los roles de la base (dueño y app de mínimo privilegio) |
| [`diseno/`](diseno) | Diseño aprobado de las pantallas e ícono |
| [`Dockerfile`](Dockerfile), [`compose.yaml`](compose.yaml) | Imagen (etapas `dev` y `prod`) y entorno de desarrollo |

### Revisión automática (DevSecOps)

| Ruta | Qué tiene |
|---|---|
| [`.github/workflows/ci.yml`](.github/workflows/ci.yml) | Las 5 revisiones en cada cambio. Resultados en la pestaña [Actions](https://github.com/Diego-Toledo1/SistemaDeAsistenciaAB/actions) |
| [`.github/dependabot.yml`](.github/dependabot.yml) | Propuestas semanales de actualización (sin versiones mayores) |
| [`.github/pull_request_template.md`](.github/pull_request_template.md) | Lista de verificación de cada pull request |
| [`.gitleaksignore`](.gitleaksignore) | Falsos positivos de la búsqueda de secretos, cada uno con su motivo |
| [`.claude/skills/`](.claude/skills) | Skills de Claude Code: buenas prácticas, memoria, revisiones de seguridad |

## Seguridad

El sistema guarda datos personales y registros laborales con valor legal (LFT arts. 804 y 805). Estos son sus controles. **No es "totalmente seguro"**: abajo están los riesgos que quedan.

**Controles que ya existen en el código:**

- **Red:** solo se entra por VPN (WireGuard). Desde internet solo queda abierto el puerto de la VPN.
- **Registros intocables:** checadas, correcciones, reglas, historiales y bitácora son de solo inserción. Lo impiden Django, un trigger de PostgreSQL y los permisos de la cuenta de la base.
- **Administradores:**
  - contraseñas con Argon2;
  - segundo factor obligatorio (app de códigos, cifrado en la base) y códigos de respaldo;
  - límites de intentos;
  - sesión de 8 horas;
  - todo queda en la bitácora.
- **Celulares:** se activan con un código de un solo uso y se pueden suspender o revocar.
- **Navegador:** política de contenido estricta (sin recursos externos), cookies seguras, HSTS, sin caché.
- **Reportes:** cifrados con AES-256 en memoria; nunca se escribe el archivo sin cifrar.
- **Secretos:** ninguno en el repositorio. Viven en las variables del servidor ([`.env.example`](.env.example) explica cada uno).

**Revisión automática en cada cambio** ([`ci.yml`](.github/workflows/ci.yml)):
- estilo y tipos;
- 1850 pruebas con PostgreSQL real;
- vulnerabilidades conocidas en dependencias (`pip-audit`);
- secretos en todo el historial (`gitleaks`);
- construcción de la imagen de producción.

**Riesgos que quedan:**
- No se ha hecho una revisión de seguridad contra un servidor de prueba.
- No hay monitoreo ni alertas.
- El cifrado de Excel usa una librería marcada como experimental.
- `main` aún no está protegida en GitHub: el plan gratuito no lo permite en repositorios privados (hace falta GitHub Pro o una organización de pago).

Más detalle: [`SECURITY.md`](SECURITY.md) y [`docs/DEVSECOPS.md`](docs/DEVSECOPS.md#5-controles-de-seguridad-del-sistema-resumen).

## Levantar el proyecto en tu computadora

**Requisitos:**
- Linux, macOS o WSL.
- Docker con Compose.
- [uv](https://docs.astral.sh/uv/).
- Node.js, solo para las pruebas de navegador.

```bash
git clone https://github.com/Diego-Toledo1/SistemaDeAsistenciaAB.git
cd SistemaDeAsistenciaAB
cp .env.example .env          # cambia todos los "cambia-esto" por valores aleatorios
uv sync                       # dependencias (Python 3.13, uv.lock)

docker compose run --rm manage manage.py migrate
docker compose run --rm manage manage.py sembrar_prueba --empleados 64 --dias 30   # datos inventados
docker compose run --rm manage manage.py crear_administrador <usuario>
docker compose up web         # http://127.0.0.1:8000
```

Para entrar:
1. Abre `http://127.0.0.1:8000/administracion/login/` con el usuario que creaste.
2. Configura la app de códigos.
3. Abre `/panel/`.

Para probar el celular: en **Panel > Celulares > Generar código de activación** obtén un código y abre `/celular/` en otra ventana.

Notas:
- `docker restart` no relee el `.env`: hay que recrear el contenedor.
- Para exportar reportes hace falta una `REPORTES_LLAVE` en el `.env` ([`.env.example`](.env.example) explica cómo generarla).
- Las checadas son de solo inserción: para empezar de cero, usa otra base (`-e DB_NAME=otra`).

## Comandos

```bash
# Las mismas revisiones que la integración continua
uv run ruff check src tests manage.py
uv run ruff format --check src tests manage.py
uv run mypy src tests
uv run pip-audit
docker compose run --rm manage -m pytest          # todas las pruebas (con PostgreSQL)
docker build --target prod .                      # imagen de producción

# Solo las reglas, sin base de datos
uv run pytest tests/dominio

# Pruebas de navegador: crean y borran su propia base con datos inventados
npm ci --ignore-scripts
npx playwright install chromium-headless-shell
tests/navegador/correr.sh
```

`sembrar_prueba` solo corre con la configuración de desarrollo y en una base sin catálogos ni personal. `manage.py` usa por omisión la configuración de producción, que no lo permite.

## Reglas de diseño

- Las reglas de negocio viven en la tabla `ConfiguracionReglas`, versionada por `vigente_desde`, y se cambian en Panel > Reglas. Nada está fijo en el código.
- Checadas, correcciones, vacaciones, configuración y bitácora son **de solo inserción**: Django lo impide, un trigger de PostgreSQL lo impide y el rol de la app no tiene `UPDATE`/`DELETE`.
- La hora de la checada la pone el servidor. Cada día se calcula en la zona horaria del puesto y cierra a su medianoche.
- Las pruebas de integración usan transacciones. No uses `transaction=True` en pytest-django: el `TRUNCATE` del reinicio choca con los triggers.
- Solo datos inventados en desarrollo: nunca datos reales de empleados.

## Operación: celulares y administradores

### Preparar un celular

1. Instalar la VPN de la empresa en el celular (Android) y dejarla "siempre activa".
2. En el panel: **Celulares > Generar código de activación**, elegir el puesto. El código se muestra una sola vez y vence a los 15 minutos.
3. En el celular, abrir `/celular/` en Chrome y escribir el código.
4. En el menú de Chrome, "Instalar app". Queda como "Asistencia A&B".
5. Aceptar el permiso de ubicación, si se va a usar (antes hace falta el aviso de privacidad).
6. Comprobar: con el celular en modo avión, abrir el ícono debe mostrar "Sin conexión". Si sale el error de Chrome, el trabajador (`sw.js`) no se instaló: revisar que carguen los archivos estáticos.

Notas sobre la app del celular:
- La instalación exige HTTPS con certificado válido; en desarrollo se prueba en `localhost`.
- Borrar los datos de Chrome quita la activación.
- El celular solo guarda las páginas "Sin conexión" y "No disponible", su estilo y su script; nunca nombres ni checadas.
- Para retirar el trabajador en el futuro no basta con borrar `sw.js`: hay que publicar en esa misma ruta uno que borre sus cachés y llame a `self.registration.unregister()`.

**Celular perdido o robado:** revocarlo en Panel > Celulares y revocar su llave en la VPN.

### Seguridad de las pantallas del celular

- Toda ruta de `/celular/` exige un celular activado. Las únicas excepciones están marcadas con `@sin_celular`: activar, el manifiesto, `sw.js` y las páginas sin conexión y no disponible, que no llevan datos.
- Cabeceras:
  - CSP estricta, sin código incrustado ni recursos externos;
  - `Permissions-Policy`: permite la ubicación y niega los demás permisos de una lista;
  - `no-store`, `nosniff` y `DENY`.
- Ninguna ruta GET de `/celular/` debe tener efectos: el trabajador hace que una navegación desde otro sitio lleve la cookie aunque sea `SameSite=Strict`.

### Crear un administrador

Hazlo en una terminal interactiva del servidor. Nunca en una tarea automática ni en un comando de despliegue: la salida contiene una contraseña y quedaría en los registros de la plataforma.

```bash
docker compose exec web python manage.py crear_administrador <usuario>
```

- **Antes:** confirma que `DJANGO_SETTINGS_MODULE` apunta a la configuración de ese entorno.
- **Qué muestra el comando:** una sola vez, una contraseña temporal, que sirve para un solo acceso y vence en 24 h.
- **Primer acceso de la persona:** pone su contraseña, configura la app del segundo factor y guarda sus códigos de respaldo.
- **No uses `createsuperuser`:** se salta este proceso y da todos los permisos.

### Recuperar el acceso de un administrador

Si perdió la app y los códigos de respaldo, o alguien que conoce su contraseña lo mantiene bloqueado, se atiende desde el servidor, con autorización:

1. Darle una contraseña temporal con `manage.py restablecer_contrasena <usuario>`. También cierra sus sesiones y conserva su app.
   - No uses `changepassword`: deja inservible una temporal pendiente y no queda en la bitácora.
2. Quitar los bloqueos en `manage.py shell` con `limites.limpiar(ambito, clave)` (de `asistencia.seguridad.limites`):
   - en los ámbitos `admin_2fa`, `admin_2fa_dia`, `admin_2fa_alta`, `admin_cambio` y `admin_respaldo`, la clave es el id de la cuenta;
   - en `admin_password`, la clave es el nombre de usuario en minúsculas.
3. Si perdió la app, borrar su `TOTPDevice` y sus `CodigoRespaldo`. La configurará de nuevo en su siguiente acceso. Debe hacerlo de inmediato, porque mientras tanto la cuenta solo tiene contraseña.

### Incidente: la temporal "ya se usó" y su dueño no la usó

Trátalo como intrusión. No basta con restablecer la contraseña, porque la app registrada puede ser del intruso:

1. Desactivar la cuenta.
2. Revisar en la bitácora `CONTRASENA_TEMPORAL_USADA` (fecha e IP), `SEGUNDO_FACTOR_CONFIGURADO` y lo que hizo después, sobre todo `CODIGO_ACTIVACION_GENERADO`.
3. Revocar los celulares que se hayan activado con códigos generados por esa cuenta.
4. Borrar su `TOTPDevice` y sus `CodigoRespaldo`, reactivarla, restablecer la contraseña y entregarla en persona.

## Para asistentes de IA

Lee [`AGENTS.md`](AGENTS.md) (o [`CLAUDE.md`](CLAUDE.md) si eres Claude Code). En resumen:

1. Al empezar, lee [`memoria/Estado actual.md`](memoria/Estado%20actual.md) y [`memoria/Para quien continúe.md`](memoria/Para%20quien%20contin%C3%BAe.md).
2. Hazle al responsable hasta tres preguntas sin respuesta por sesión, y anota la respuesta con su fecha.
3. No cambies reglas de negocio sin aprobación.
4. No edites ni borres registros.
5. No toques producción sin autorización.
6. No escribas secretos ni datos reales.
7. No digas que una prueba pasó sin haberla visto pasar.
