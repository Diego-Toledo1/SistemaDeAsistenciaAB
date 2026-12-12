---
tipo: guia
creada: 2026-12-12
actualizada: 2026-12-12
---

# Restaurar el proyecto en otra computadora

Motivo: el 2026-12-12 el usuario migra de Linux (Omarchy) a Windows para usar Microsoft Office. Todo lo necesario para seguir está en el repositorio privado de GitHub (`Diego-Toledo1/SistemaDeAsistenciaAB`).

## Qué está en GitHub

- Código, pruebas, Docker, `ESPECIFICACION.md`.
- Memoria del proyecto (este vault): `memoria/`.
- Skills del proyecto: `.claude/skills/`.
- Memoria personal de Claude Code (preferencias de trabajo): respaldo en `.claude/memoria-claude/`.
- `.gitattributes` fuerza finales de línea LF para que los scripts de shell sigan funcionando en Docker al clonar desde Windows.

## Qué NO está en GitHub (a propósito)

| Elemento | Por qué | Qué hacer |
|---|---|---|
| `.env` | Tiene secretos locales | Regenerarlo desde `.env.example` (o copiarlo a mano por USB o gestor de contraseñas, nunca por git) |
| Base de datos de la demo (volumen Docker `asistencia-ab_pgdata`) | Datos ficticios | Volver a sembrar con `sembrar_prueba` |
| `.obsidian/` | Configuración personal de Obsidian | Opcional: copiarla a mano; Obsidian la crea de nuevo |
| `.venv/`, `node_modules/`, cachés, `.ui-check/` | Se regeneran | Reinstalar dependencias |
| Conversaciones de Claude Code | Locales de la máquina | No hacen falta: el contexto vive en `memoria/` |

## Pasos en Windows (recomendado: WSL2)

El proyecto usa Docker y scripts de shell. Lo más fiel al entorno actual es trabajar dentro de WSL2.

1. Instalar WSL2 con Ubuntu (`wsl --install`) y Docker Desktop con el motor WSL2.
2. Dentro de Ubuntu (WSL): instalar git, `gh`, Python y Node; `gh auth login`.
3. Clonar **dentro del sistema de archivos de WSL** (por ejemplo `~/AB_SISTEMAWEB_DE_ASISTENCIA`), no en `C:\`: es más rápido y evita problemas de permisos y finales de línea.
4. Crear `.env` desde `.env.example` y generar secretos nuevos.
5. Levantar Docker Compose y sembrar los datos de prueba.
6. Instalar Claude Code dentro de WSL y abrirlo en la carpeta del proyecto.
7. Restaurar la memoria personal de Claude: copiar `.claude/memoria-claude/*.md` a `~/.claude/projects/<ruta-del-proyecto-codificada>/memory/` (la carpeta la crea Claude Code la primera vez que se abre el proyecto; la ruta codificada cambia los `/` por `-`).
8. Obsidian para Windows: abrir como vault la carpeta del proyecto (desde Windows se ve en `\\wsl$\Ubuntu\home\<usuario>\AB_SISTEMAWEB_DE_ASISTENCIA`).
9. Comprobar: correr la suite de pruebas y las de navegador antes de seguir.

## Antes de formatear

- Verificar en github.com que el último commit esté arriba.
- Si se quiere conservar `.env` u `.obsidian/`, copiarlos a una USB; `.env` solo tiene valores de la demo local.
