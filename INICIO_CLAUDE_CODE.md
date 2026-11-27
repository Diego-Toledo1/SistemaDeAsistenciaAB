# Cómo trabajar desde Claude Code

Abre Claude Code en la carpeta del proyecto:

```bash
cd /home/asta/AB_SISTEMAWEB_DE_ASISTENCIA && claude
```

Claude Code lee `CLAUDE.md` en automático y encuentra la skill `memoria-obsidian` en `.claude/skills/`. Para comprobar que la ve, escribe `/memoria-obsidian` o pregúntale "¿qué skills tienes?".

## 1. Al empezar una sesión (pega esto)

```
Usa la skill memoria-obsidian para cargar la memoria del proyecto: lee Estado actual, Pendientes y la última sesión en memoria/. Resúmeme en máximo 5 líneas dónde nos quedamos, cuál es el próximo paso y qué está esperando mi respuesta. No escribas código todavía; espera mi instrucción.
```

## 2. Durante la sesión

Trabaja normal. Si pides algo nuevo o cambias un requisito, Claude lo anota en Obsidian. Para forzarlo:

```
Anota esto en la memoria de Obsidian.
```

## 3. Al terminar (pega esto)

```
Cierra la sesión con la skill memoria-obsidian: crea la nota de sesión, reescribe Estado actual y actualiza Pendientes y Decisiones. Dime qué notas actualizaste.
```

## Fase 1

Para arrancarla en una terminal:

```bash
cd /home/asta/AB_SISTEMAWEB_DE_ASISTENCIA && claude "Lee INICIO_CLAUDE_CODE.md y sigue las instrucciones de la seccion Fase 1"
```

Instrucciones para Claude Code:

1. Carga la memoria con la skill `memoria-obsidian` y dame el resumen corto.
2. Aplica la skill `buenas-practicas` durante todo el trabajo.
3. **Alcance de la Fase 1 (solo esto):**
   - Repositorio git con `.gitignore` (incluye `.env`). Pregúntame qué hacer con `.obsidian/` y `memoria/` en git.
   - Estructura del proyecto: Django + PostgreSQL con Docker Compose para desarrollo local, `.env.example` sin secretos, y herramientas de calidad (pruebas, linter, verificación de tipos).
   - Modelo de datos según `ESPECIFICACION.md` y `references/controles-ab.md`:
     - catálogos: Estado, Empresa / Servicio, Puesto (con zona horaria);
     - Empleado (alta, baja, horario);
     - dispositivo del puesto;
     - checada (solo inserción);
     - corrección auditada;
     - configuración de reglas (tolerancia de entrada 15 min, descanso domingo, comida regla B sin tolerancia);
     - bitácora.
   - Lógica de dominio pura, sin base de datos ni HTTP: siguiente botón según el estado, retardo, falta e incidencias de comida, con pruebas en los bordes (minuto 15 / 16, 59 / 60 / 61 min de comida, domingo, zonas horarias).
4. **Fuera de alcance:** pantallas del celular (PWA), panel del administrador, exportación, despliegue en Vultr.
5. **Antes de crear archivos**, muéstrame el plan (estructura de carpetas, modelos y campos, dependencias con su justificación) y espera mi aprobación.
6. Al terminar, reporta como indica `buenas-practicas` y cierra la sesión en la memoria.
