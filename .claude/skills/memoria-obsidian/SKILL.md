---
name: memoria-obsidian
description: Memoria persistente del proyecto "Registro de asistencia A&B" guardada en el vault de Obsidian (carpeta memoria/ del proyecto). Úsala SIEMPRE al empezar una sesión de trabajo en este proyecto, antes de escribir código o responder sobre el estado del sistema; cuando el usuario pregunte dónde nos quedamos, qué falta, qué se decidió o qué pidió antes; cuando pida algo nuevo o cambie un requisito (PIN, comida, faltas, reportes, infraestructura, etc.); cuando se tome una decisión; y al cerrar la sesión o cuando diga "cierra sesión", "guarda en Obsidian", "actualiza la memoria" o "anota esto". Aunque no mencione Obsidian, si el trabajo cambia el estado del proyecto, la memoria se actualiza con esta skill.
---

# Memoria del proyecto en Obsidian

El proyecto cambia constantemente y se trabaja en varias sesiones (chat de Claude Desktop para definir, Claude Code en la terminal para programar). Ninguna sesión recuerda a la anterior por sí sola: **esta memoria es lo que da continuidad**. Si no se lee al empezar, se repiten preguntas que el usuario ya respondió; si no se escribe al cerrar, la siguiente sesión empieza a ciegas.

## Dónde está

- Vault de Obsidian = **la carpeta del proyecto**: `/home/asta/AB_SISTEMAWEB_DE_ASISTENCIA`
- Memoria: `memoria/` (rutas de abajo, relativas a la raíz del proyecto)
- Especificación funcional vigente: `ESPECIFICACION.md` (raíz)

Obsidian lee Markdown plano: lee y escribe los archivos directamente con las herramientas normales (Read / Write / Edit / Bash). Obsidian detecta los cambios solo. **No toques `.obsidian/`**: es la configuración del usuario y Obsidian la reescribe mientras está abierto.

| Nota | Para qué | Cómo se actualiza |
|---|---|---|
| `memoria/00 Inicio.md` | Índice | Rara vez |
| `memoria/Estado actual.md` | Dónde nos quedamos, próximo paso, qué espera respuesta | **Se reescribe completa** al cerrar cada sesión |
| `memoria/Contexto.md` | Qué es el proyecto, personas, principios, infraestructura, stack | Solo cuando cambia algo de fondo |
| `memoria/Decisiones.md` | Registro cronológico D-001, D-002… | Se **agrega al final**; nunca se borra |
| `memoria/Pendientes.md` | Preguntas abiertas y tareas | Se marcan `[x]` y se agregan nuevas |
| `memoria/Peticiones/P-NNN Título.md` | Una nota por cada cosa que pide el usuario, con su historial | Se actualiza la versión vigente y se agrega al historial |
| `memoria/Sesiones/AAAA-MM-DD SNN - Título.md` | Bitácora de cada sesión | Una nota nueva por sesión |
| `memoria/Plantillas/` | Plantillas de Sesión y Petición | No se tocan |

## Al empezar una sesión

1. Lee `memoria/Estado actual.md` y `memoria/Pendientes.md`.
2. Lee la última sesión: `ls memoria/Sesiones | sort | tail -1`.
2b. Lee `memoria/Para quien continúe.md` (traspaso del 2026-12-21): haz las preguntas que sigan sin respuesta, como máximo tres por sesión, y di los recordatorios cuando la tarea toque su tema.
3. Si la tarea toca un tema concreto, lee su petición (`grep -l "tema" memoria/Peticiones/*.md`) y la sección correspondiente de `ESPECIFICACION.md`. Lee `Contexto.md` si no conoces el proyecto.
4. Dale al usuario un resumen corto (5 líneas como máximo): dónde nos quedamos, qué sigue, qué está esperando su respuesta, y las preguntas del paso 2b. Luego continúa con lo que pidió.

No leas todas las peticiones de golpe; carga solo lo que la tarea necesita. Para ver el estado de todas: `grep -H "^estado:" memoria/Peticiones/*.md`.

## Durante la sesión

**Petición nueva** (el usuario pide algo que no existe):
- Siguiente número: `ls memoria/Peticiones | sort | tail -1` → suma 1, con tres dígitos (P-013).
- Crea `memoria/Peticiones/P-NNN Título corto.md` a partir de `memoria/Plantillas/Plantilla Petición.md`, sustituyendo los `{{…}}` por valores reales.
- En el historial, anota lo que pidió con sus propias palabras resumidas: es la referencia si después cambia de opinión.

**Cambio a una petición existente** (el usuario modifica algo que ya había pedido):
- Reescribe **"Versión vigente"** para que diga lo que aplica hoy.
- **Agrega** una línea al **Historial**: `**AAAA-MM-DD** Cambio: antes X, ahora Y (motivo: …)`. No borres líneas del historial: el usuario necesita ver cómo evolucionó cada requisito, porque el jefe todavía no aprueba nada y puede pedir volver atrás.
- Actualiza `estado` y `actualizada` en el frontmatter.

**Decisión** (se acuerda algo): agrégala al final de `Decisiones.md` bajo la fecha de hoy, con el siguiente número D-NNN y un enlace a la petición. Si reemplaza otra, tacha la anterior (`~~…~~`) y escribe "Reemplazada por D-NNN". Si cambia el comportamiento del sistema, actualiza también `ESPECIFICACION.md`.

**Pendiente** (surge una pregunta sin respuesta o una tarea): agrégala a `Pendientes.md` con enlace a su petición.

Escribe en el momento en que pasan las cosas, no solo al final: si la sesión se corta, lo importante ya quedó guardado.

## Al cerrar una sesión

Hazlo cuando el usuario lo pida, al terminar un bloque grande de trabajo, o antes de despedirte.

1. Crea la nota de sesión: `memoria/Sesiones/AAAA-MM-DD SNN - Título.md` (SNN = número de la última sesión + 1, con dos dígitos), con la plantilla `Plantilla Sesión.md`. Llena: qué se hizo, decisiones, peticiones tocadas, dónde se quedó, qué faltó, próxima sesión. Si ya hay una nota de sesión de hoy en esta misma conversación, actualízala en vez de crear otra.
2. **Reescribe** `memoria/Estado actual.md` completo: dónde nos quedamos, próximo paso concreto, qué espera respuesta del usuario. Actualiza `actualizado` y `ultima_sesion`.
3. Actualiza `Pendientes.md` (marca lo resuelto con la fecha, agrega lo nuevo).
4. Dile al usuario en una o dos líneas qué notas actualizaste.

## Formato

- Español. Fechas absolutas `AAAA-MM-DD`, nunca "ayer" ni "la semana pasada": la nota se va a leer meses después.
- Frontmatter YAML en cada nota (`tipo`, fechas, `estado`…). Valores de `estado` en peticiones: `nueva`, `en-definicion`, `definida`, `en-desarrollo`, `hecha`, `descartada`.
- Enlaces internos con wikilinks sin extensión: `[[P-003 Hora de comida obligatoria]]`, `[[Estado actual]]`. Mantén nombres de archivo estables; si renombras uno, corrige los enlaces que lo apuntan.
- Notas cortas y escaneables: viñetas, sin relleno.
- `aprobado_jefe: false` por defecto. Solo cámbialo cuando el usuario diga explícitamente que el jefe aprobó.

## Qué nunca se guarda aquí

El vault puede sincronizarse o compartirse. **Nunca** escribas contraseñas (tampoco las contraseñas mensuales de los reportes), llaves o configuraciones de WireGuard, credenciales de Vultr o Coolify, tokens, ni datos personales de empleados (nombres reales, teléfonos, ubicaciones). Si hace falta referirse a un secreto, escribe dónde está guardado, no su valor.

## Ejemplo de cambio

El usuario dice: "Al final el jefe dijo que sí quiere PIN de 4 dígitos".

- `P-002 Identificación del empleado.md` → "Versión vigente": nombre escrito a mano + PIN de 4 dígitos. Historial: `**2026-12-03** Cambio: antes sin PIN (pendiente de evaluar), ahora PIN de 4 dígitos (motivo: lo pidió el jefe).` `estado: definida`, `actualizada: 2026-12-03`.
- `Decisiones.md` → `**D-018** PIN de 4 dígitos además del nombre. → [[P-002 Identificación del empleado]]`, y D-010 tachada con "Reemplazada por D-018".
- `Pendientes.md` → `[x] PIN: sí o no (2026-12-03, sí)`.
- `ESPECIFICACION.md` → sección 2 actualizada.
