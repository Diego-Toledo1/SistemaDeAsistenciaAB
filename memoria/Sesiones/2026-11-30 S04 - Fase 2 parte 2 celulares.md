---
tipo: sesion
numero: 4
fecha: "2026-11-30"
donde: Claude Code (terminal)
---

# S04: Fase 2, parte 2 (celulares y acceso de administradores)

## Qué se hizo

- Subido a GitHub el commit `c5befec` (parte 1 de la Fase 2).
- **Celulares:** servicios de códigos, activación y revocación; acceso denegado por defecto en `/celular/`; cookie; pantalla de activación; admin de Django con confirmación al revocar.
- **Acceso de administradores:** segundo factor obligatorio con `django-otp` 1.7.5, códigos de respaldo de un solo uso, límites de intentos y cierre de sesión con el segundo factor pendiente.
- **Infraestructura de seguridad:** límites en base de datos, válidos entre procesos; lectura de la IP solo desde proxies confiables; ocultación de credenciales en reportes de error.
- **Documentación:** se retiraron los emojis de los archivos del proyecto (D-042).

- **Cuentas de administrador (P-016):** alta y restablecimiento desde el servidor, contraseña temporal de un solo acceso y cambio obligatorio.

## Revisión independiente

Un agente revisor, en solo lectura y a petición del usuario, examinó el código por bloques.

| Hallazgo | Severidad | Estado |
|---|---|---|
| Carrera que podía dejar una cuenta sin segundo factor | Media-alta | Corregido, con prueba |
| Espera de `django-otp` contraria a D-033 | Media | Corregido (D-040), con prueba |
| Fallos de acceso sin registro por debajo del límite | Media | Corregido, con prueba |
| Pruebas que no detectaban la ausencia del control | Media | Corregidas |
| Sesión con segundo factor pendiente sin cierre posible | Media-baja | Corregido, con prueba |
| Posible interbloqueo entre códigos de respaldo y su regeneración | Media-baja | Corregido; no reproducido |
| Credenciales visibles en reportes de error (latente) | Media-baja | Corregido, con prueba |
| Cambio de app sin código vigente | Media-baja | Corregido (D-039), con prueba |
| Tope diario con ventana fija: admitía hasta 38 fallos en torno al cambio | Media-baja | Corregido con ventana deslizante, con prueba |
| Sesión verificada acortada al repetir la contraseña | Media-baja | Corregido, con prueba |
| Bloqueo sostenido de app y respaldo por quien tenga la contraseña | Media-baja | Aceptado; recuperación documentada en `README.md` |
| P-016: una sesión anterior podía anular un restablecimiento | Media | Corregido, con prueba |
| P-016: restablecer podía afectar a otra cuenta con distinta capitalización | Baja | Corregido, con prueba |
| P-016, segunda revisión: reescritura del hash durante un restablecimiento, y otros cuatro | Baja | Corregidos; con prueba los de código |
| P-016, repaso propio: alta de app o respaldos en curso durante un restablecimiento | Baja | Corregido, con prueba |
| Doble envío al activar | Media-baja | Pendiente, parte 4 |

## Verificación

- 284/284 pruebas en Docker, incluidas las de concurrencia con conexiones simultáneas a PostgreSQL. ruff y mypy sin errores.
- Pruebas de mutación: se retiraron controles uno por uno para confirmar que las pruebas lo detectan. Sobrevivió una, por una protección CSRF redundante; otra que sobrevivió llevó a agregar una prueba.

## Decisiones

- D-032 a D-042.

## Peticiones tocadas

- [[P-015 Fase 2 celular del puesto]], [[P-016 Alta y contraseña de administradores]] (nueva)

## Riesgos residuales

- La clave de la app del segundo factor se guarda sin cifrar en la base.
- Una cuenta nueva puede ser tomada por quien conozca su contraseña antes de configurar el segundo factor; reducido con P-016 (temporal por persona, un acceso, 24 h).
- Quien conozca la contraseña de un administrador puede mantener bloqueados su app y sus respaldos; se resuelve desde el servidor (`README.md`).
- Límite de contraseña solo por cuenta, no por IP.
- Sin probar: navegador, app de códigos real, IP detrás de Coolify.

## Dónde se quedó

Parte 2 terminada, confirmada en git y subida a GitHub. Las últimas correcciones, posteriores al repaso final, se verificaron con pruebas y mutaciones, sin otra revisión independiente.

## Qué faltó

- Partes 3 a 7 de P-015.

## Próxima sesión

Seguir con la parte 3 (checadas).
