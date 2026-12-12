---
tipo: sesion
numero: 12
fecha: "2026-12-12"
donde: Claude Code (terminal, Linux)
---

# S12: Respaldo para migrar a Windows

## Qué se hizo

- El usuario migra de Linux a Windows para usar Microsoft Office.
- Se comprobó que código y `memoria/` ya estaban en GitHub (repositorio privado, sin commits pendientes).
- Se agregó `.gitattributes` (LF en todo el texto) para que los scripts de shell de Docker no se rompan al clonar en Windows.
- Respaldo en el repositorio de la memoria personal de Claude Code: `.claude/memoria-claude/`.
- Guía nueva: [[Restaurar en otra computadora]].
- Archivo .tar.gz con toda la memoria (incluida la configuración `.obsidian/`) fuera del repositorio, para que el usuario lo guarde en USB o nube.
- Se dejó por escrito en [[Estado actual]] que lo primero de la próxima sesión es comprobar el entorno.

## Decisiones

- Ninguna de negocio. Recomendación (no decisión): trabajar en Windows dentro de WSL2 con Docker Desktop.

## Peticiones tocadas

- Ninguna.

## Dónde se quedó

- Todo en GitHub; respaldo .tar.gz generado en la carpeta personal del usuario.

## Qué faltó

- Que el usuario copie el .tar.gz (y, si lo quiere, `.env`) fuera de la computadora antes de formatear.

## Próxima sesión

1. Comprobar el entorno en Windows (lista en [[Estado actual]]).
2. Corregir antipatrones de las pruebas de navegador.
3. Resúmenes visuales mensual y semanal (D-146).
