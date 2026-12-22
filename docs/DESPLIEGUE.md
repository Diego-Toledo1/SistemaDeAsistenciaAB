# Despliegue: plan y lista de verificación

Fecha de corte: **2026-12-21**. Estado: **el sistema nunca se ha desplegado.** No hay VPS contratado. Todo lo de abajo es el plan acordado (ESPECIFICACION.md, sección 10; `memoria/Peticiones/P-010 Infraestructura y acceso privado.md`) más lo que el código ya prepara y lo que falta construir.

Regla: no se toca producción (VPS, Coolify, WireGuard, DNS) sin autorización explícita de la empresa. Ningún secreto se escribe en este repositorio.

---

## 1. Arquitectura objetivo

```
  Celulares de los puestos         Computadoras de administradores      Dell PowerEdge (oficina)
  (app WireGuard, siempre activa)  (cliente WireGuard)                  (cliente WireGuard)
               \                          |                                  /
                \                         |                                 /
                 +------------- túnel WireGuard (UDP) ---------------------+
                                          |
                     Internet: SOLO el puerto UDP de WireGuard abierto
                                          |
   +------------------------- VPS Vultr (Ubuntu 24.04 LTS) ------------------------+
   |  WireGuard (wg-easy)    Coolify (proxy HTTPS)    Django (app)    PostgreSQL 17 |
   |  SSH, Coolify, wg-easy y la app escuchan SOLO en la interfaz de la VPN         |
   +-------------------------------------------------------------------------------+
                                          |
                      Respaldo nocturno de la base -> Dell (por la VPN)
```

| Pieza | Decisión | Estado |
|---|---|---|
| Proveedor | Vultr, lo contrata la empresa (propuesta: centro de datos en Ciudad de México) | Decidido, no contratado |
| Tamaño | 4 vCPU, 8 GB RAM, 80-160 GB SSD | Propuesta |
| Sistema operativo | Ubuntu Server 24.04 LTS | Propuesta |
| Despliegue | Coolify en el mismo VPS (despliega, certificados, respaldos); su panel solo por VPN | Propuesta; hay dos alternativas en 1.1 |
| VPN | WireGuard en el VPS, administrado con wg-easy (un QR por dispositivo) | Decidido (D-018) |
| Respaldo | Dell de la oficina como destino de respaldos nocturnos, fuera del VPS | Propuesta |
| Alternativa de VPN | Tailscale o NetBird, de pago por dispositivo | Solo si wg-easy no alcanza |

## 1.1 Tres alternativas para el despliegue oficial

Las tres usan el mismo VPS de Vultr, el mismo código y el Dell de la oficina para los respaldos. Cambian dos cosas: **con qué se despliega** (Coolify o archivos en el repositorio) y **qué VPN se usa** (WireGuard propio o una VPN administrada). La decisión es de la empresa; nada de esto está aprobado.

### A. Plan acordado: Vultr + WireGuard (wg-easy) + Coolify

```
internet --UDP WireGuard--> VPS [ wg-easy | Coolify (Traefik, HTTPS) | Django | PostgreSQL ]
```

- **Qué es:** lo que se acordó al principio (P-010, D-016, D-018). Coolify es un panel web que despliega desde GitHub, guarda las variables, renueva el certificado, programa tareas y respaldos.
- **A favor:** se opera desde un panel web, sin línea de comandos para el día a día (desplegar, ver registros, reiniciar, programar `limpiar_seguridad`, respaldar a un almacenamiento externo).
- **En contra:**
  - Coolify es una pieza grande con control total del servidor. Su panel (puerto 8000) y sus servicios de tiempo real (6001 y 6002) deben quedar **solo dentro de la VPN**, y hay que actualizarlo seguido.
  - Su configuración vive en la base de Coolify, no en git: rehacer el servidor desde cero es manual.
  - Usa memoria y disco extra en el VPS.
- **Para quién:** un equipo que prefiere un panel y tiene conocimientos básicos de Linux y Docker.

### B. Sin Coolify: Vultr + WireGuard (wg-easy) + Docker Compose en el repositorio

```
internet --UDP WireGuard--> VPS [ wg-easy | Caddy o Traefik (HTTPS) | Django (gunicorn) | PostgreSQL ]
                                 todo definido en compose.prod.yaml + scripts del repositorio
```

- **Qué es:** el mismo servidor, sin panel. Un `compose.prod.yaml` y unos scripts cortos en el repositorio (desplegar, respaldar, restaurar) más dos tareas de systemd (respaldo nocturno y `limpiar_seguridad`).
- **A favor:**
  - Menos piezas y menos superficie de ataque.
  - **Todo queda en git** (infraestructura como código): se revisa en un pull request, pasa por la integración continua y se puede rehacer en un VPS de prueba idéntico.
  - Menos consumo de memoria.
- **En contra:**
  - Sin panel: desplegar, ver registros y restaurar se hace por SSH, dentro de la VPN.
  - Hay que escribir y probar los scripts.
  - Caddy necesita una versión con el módulo de tu proveedor de DNS para el certificado por desafío DNS; Traefik lo trae incluido.
- **Para quién:** un equipo con alguien cómodo con Linux.

### C. VPN administrada: Vultr + Tailscale (o NetBird) + Docker Compose

```
internet (ningún puerto abierto) <--salida-- VPS [ Tailscale | Django (gunicorn) | PostgreSQL ]
celulares con la app de Tailscale ("VPN siempre activa")
```

- **Qué es:** igual que B, pero la VPN la administra un servicio externo. El VPS no abre **ningún** puerto de entrada: el cliente de Tailscale sale hacia afuera.
- **A favor:**
  - Ningún puerto abierto en el VPS.
  - Altas, bajas y reglas de acceso de los dispositivos desde un panel web.
  - Tailscale puede emitir el certificado HTTPS para el nombre interno (`*.ts.net`), así que **no hace falta dominio propio**.
  - No hay que mantener wg-easy.
- **En contra:**
  - Depende de un servicio externo y de su precio. El tráfico va cifrado de extremo a extremo, pero la lista de dispositivos vive en su nube.
  - Se paga cada mes por usuario o dispositivo: con más de 100 celulares hay que revisar el plan vigente.
  - Los celulares compartidos se registran con llaves de autorización etiquetadas, no con cuentas personales.
  - Cambia D-018 (servidor WireGuard propio en el VPS): necesita aprobación.
  - NetBird es una opción abierta que se puede alojar uno mismo, pero entonces vuelve a haber algo que administrar.
- **Para quién:** una empresa que prefiere pagar por no administrar la VPN ni el dominio.

### Comparación

| | A. Coolify | B. Compose en el repo | C. VPN administrada |
|---|---|---|---|
| Puertos abiertos a internet | 1 (UDP de WireGuard) | 1 (UDP de WireGuard) | Ninguno |
| Panel web para operar | Sí (Coolify y wg-easy) | Solo wg-easy | Sí (el de la VPN) |
| Infraestructura en git | No | Sí | Sí |
| Dominio propio | Sí | Sí | No es necesario |
| Costo además del VPS y el dominio | Ninguno | Ninguno | Plan mensual de la VPN |
| Piezas que mantener actualizadas | wg-easy, Coolify, Traefik | wg-easy, Caddy o Traefik | Cliente de la VPN |
| Dificultad de montaje | Media | Media-alta | Baja-media |
| Cambia una decisión aprobada | No | No (Coolify era propuesta) | Sí (D-018) |

**Recomendación (de Claude, por aprobar):** **B**. Es un solo sistema para 4 administradores: el panel de Coolify aporta poco y agrega la pieza más grande que hay que proteger. Además, con B todo queda en el repositorio y pasa por la integración continua (`docs/DEVSECOPS.md`). Si el equipo que recibe no tiene a nadie que administre Linux, **A** sigue siendo válida. **C**, si la empresa prefiere pagar para no mantener la VPN ni el dominio.

### Igual en las tres

- **Docker se salta el firewall.** Un puerto publicado con `ports:` en Docker queda abierto aunque UFW diga que no. Publica solo en la IP de la VPN (`10.x.x.x:443:443`) o no publiques y usa la red interna de Docker. Comprueba desde fuera de la VPN con un escaneo de puertos.
- Las piezas de la sección 3 hacen falta en las tres (en A el compose es para Coolify; en B y C es `compose.prod.yaml`).
- Respaldo nocturno fuera del VPS (Dell por la VPN o almacenamiento de objetos de Vultr) y **una restauración probada** antes de usar datos reales.
- Antes de producción, un **VPS de prueba** con la misma alternativa, datos inventados y la revisión de seguridad.

## 2. Lo que el código ya trae para producción

- `manage.py` usa por omisión `config.settings.base`, que es la configuración segura: `DEBUG` apagado, `SECURE_SSL_REDIRECT`, HSTS de un año, cookies `Secure`, `HttpOnly` y `SameSite=Strict`, sesión de 8 horas, `nosniff`, referer `same-origin`. `config.settings.dev` relaja esto y **nunca** se usa en el servidor.
- `SECURE_PROXY_SSL_HEADER` confía en `X-Forwarded-Proto` (el proxy de Coolify termina HTTPS). `DJANGO_PROXIES_CONFIABLES` limita de qué redes se acepta la IP reenviada.
- CSP estricta sin código incrustado ni recursos externos en celular, panel y admin.
- `Dockerfile` con etapa `prod`: imagen `python:3.13-slim`, sin dependencias de desarrollo, usuario sin privilegios.
- Rol de base de datos de mínimo privilegio (`docker/postgres/init/01-roles.sh`): la app no puede modificar ni borrar tablas de solo inserción.
- Una llave mal formada (`REPORTES_LLAVE`, `SEGUNDO_FACTOR_LLAVE`) impide arrancar; si falta, `manage.py check --deploy` lo avisa.
- Comandos de operación: `crear_administrador`, `restablecer_contrasena`, `reactivar_administrador`, `cifrar_segundo_factor`, `limpiar_seguridad` (ver README.md).

## 3. Lo que falta construir antes de desplegar

Estas piezas **no existen** todavía; son trabajo de programación, no solo de configuración:

1. **Servidor de aplicaciones.** No hay `gunicorn` (u otro servidor WSGI) en las dependencias y la etapa `prod` del `Dockerfile` no tiene `CMD`. Agregarlo con `uv add gunicorn` y definir el arranque.
2. **Archivos estáticos.** No hay forma de servirlos con `DEBUG` apagado (CSS y JS del celular y del panel). Opciones: WhiteNoise dentro de Django o servirlos desde el proxy, con `collectstatic` en la construcción de la imagen. El trabajador de la PWA (`/celular/sw.js`) y el manifiesto ya los sirve una vista de Django; pero el trabajador guarda en caché el CSS y JS de las páginas sin conexión: si los estáticos no cargan, el celular muestra el error de Chrome en lugar de "Sin conexión".
3. **Compose de producción.** `compose.yaml` es solo de desarrollo (monta el código, usa `runserver`). Hace falta uno para Coolify: imagen `prod`, sin volumen del código, servicio de migraciones con el rol dueño separado del servicio web con el rol de la app.
4. **Respaldos.** No hay script de respaldo. Definir: `pg_dump` diario (Coolify lo ofrece) y copia fuera del VPS, al Dell por la VPN. Probar una restauración completa antes de usar el sistema con datos reales.
5. **Tarea diaria** `manage.py limpiar_seguridad` (tarea programada de Coolify).
6. **Prueba de la página 404 con `DEBUG=False`** (hoy las pruebas de navegador corren con `DEBUG`).

## 4. Variables de entorno de producción

La lista completa, con explicación, está en `.env.example`. En el servidor viven en las variables de Coolify, nunca en el repositorio.

| Variable | En producción |
|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.base` |
| `DJANGO_SECRET_KEY` | Aleatoria, propia del servidor |
| `DJANGO_DEBUG` | `false` |
| `DJANGO_ALLOWED_HOSTS` | El nombre del dominio interno |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://<dominio>` |
| `DJANGO_ADMIN_RUTA` | Una ruta propia, no obvia (sin ella se usa `administracion/`) |
| `DJANGO_PROXIES_CONFIABLES` | La red del proxy de Coolify; comprobar que la IP registrada en la bitácora es la real (la VPN también puede ocultarla) |
| `REPORTES_LLAVE` | 32 bytes en base64. **Respaldarla aparte de la base**: sin ella no se leen las contraseñas mensuales guardadas. Todos los contenedores deben tener la misma. |
| `SEGUNDO_FACTOR_LLAVE` | 32 bytes en base64, distinta de la anterior. Después de ponerla: `manage.py cifrar_segundo_factor` |
| `POSTGRES_PASSWORD`, `DB_OWNER_PASSWORD`, `DB_APP_PASSWORD` | Aleatorias, distintas |
| `LIMITE_*`, `CELULAR_*`, `ADMIN_*`, `REPORTES_REEMPLAZOS_MES` | Los valores de `.env.example` salvo que la empresa pida otros |

Las llaves las genera la empresa (o quien opere el servidor) en el servidor; nadie las comparte por chat ni correo.

## 5. Lista de verificación, en orden

### Infraestructura

- [ ] La empresa contrata el VPS en Vultr.
- [ ] Ubuntu 24.04 actualizado, usuario sin root para administrar, SSH solo con llave.
- [ ] Firewall: solo el puerto UDP de WireGuard abierto hacia internet.
- [ ] wg-easy instalado; su panel accesible solo por la VPN.
- [ ] SSH, Coolify y la app escuchando solo en la interfaz de la VPN. Comprobar desde fuera de la VPN que nada responde.
- [ ] Dominio propio y certificado HTTPS válido. La PWA exige HTTPS con certificado real aun dentro de la VPN. Como el sistema no es público, el certificado se obtiene por desafío DNS.

### Aplicación

- [ ] Construir lo de la sección 3.
- [ ] Variables de la sección 4 cargadas en Coolify.
- [ ] Migraciones con el rol dueño; la app arranca con el rol de la app.
- [ ] `manage.py check --deploy` sin avisos.
- [ ] Registro de consultas del proxy: desactivarlo o filtrarlo para `/panel/` (el nombre buscado va en la URL, D-092).
- [ ] PostgreSQL: `log_min_error_statement` ajustado para que un INSERT fallido no deje en el log el texto de una duda ni la ubicación de una checada (D-103).
- [ ] Crear los administradores **en una terminal interactiva**, nunca en un comando de despliegue (la salida muestra la contraseña temporal).
- [ ] Tarea diaria `limpiar_seguridad`.
- [ ] Respaldo diario y una restauración probada.

### Datos y celulares

- [ ] Reglas vigentes cargadas en Panel > Reglas (tolerancia, días laborales, comida, festivos).
- [ ] Catálogos reales (empresas, zonas, ciudades, servicios, puestos con su zona horaria).
- [ ] Horarios.
- [ ] Empleados por importación de Excel. **La fecha de ingreso debe ser el día en que empieza a usarse el sistema**, no la antigüedad en la empresa; si no, el sistema cuenta faltas en los días anteriores.
- [ ] Aviso de privacidad listo antes de pedir la ubicación a personal real.
- [ ] Cada celular: llave de WireGuard (QR de wg-easy, "VPN siempre activa"), abrir `/celular/` en Chrome, escribir el código de Panel > Celulares, "Instalar app", permiso de ubicación. Procedimiento completo en README.md, "Preparar un celular".
- [ ] Prueba en un Android real: instalación, modo avión (debe mostrar "Sin conexión"), VPN cortada.
- [ ] Prueba con personas mayores antes de repartir los celulares.

### Seguridad antes de abrir

- [ ] Revisión de ciberseguridad con las skills de `.claude/skills/` contra un servidor de prueba, nunca contra producción con datos reales.
- [ ] Escaneo de secretos del historial con gitleaks (lo corre la integración continua en cada cambio; `docs/DEVSECOPS.md`).
- [ ] `uv run pip-audit` sin vulnerabilidades conocidas (también en la integración continua).
- [ ] Escaneo de puertos desde fuera de la VPN: solo responde el puerto de WireGuard (o ninguno en la alternativa C).

## 6. Operación

- **Perder un celular:** revocarlo en Panel > Celulares y revocar su llave en wg-easy.
- **Administrador sin acceso:** README.md, "Recuperar el acceso de un administrador".
- **Contraseña temporal usada por otra persona:** README.md, "Incidente".
- **Perder `REPORTES_LLAVE`:** ESPECIFICACION.md, 7.3 (contraseña nueva del mes, con la contraseña del administrador).
- **Actualizar:** solo desde `main` con la integración continua en verde. Coolify (A) o el script de despliegue (B y C) reconstruye la imagen; las migraciones corren con el rol dueño antes de reemplazar el contenedor. Mientras convivan dos contenedores, deben tener la misma `REPORTES_LLAVE`.
- **Retirar la PWA** algún día: publicar un `sw.js` que borre sus cachés y se dé de baja; borrar el archivo no basta.
- **Conservación:** registros durante la relación laboral y un año después de la baja (LFT arts. 804 y 805). Qué hacer al vencer el plazo sigue pendiente.
