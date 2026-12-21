---
tipo: peticion
id: P-025
estado: hecha
creada: "2026-12-21"
actualizada: "2026-12-21"
aprobado_jefe: false
---

# P-025: Selector de empresa

## Versión vigente

- Selector fijo en la barra de arriba de todo el panel: A&B, Shalom, Zabdi o "Todas las empresas" (D-161).
- Se guarda en la sesión del administrador; al entrar, "Todas". Filtra Inicio, Resúmenes, Empleados, Asistencia, Incidencias, Mensajes y la cuenta del menú; Reportes la trae preseleccionada.
- Sustituye el filtro "Empresa" de cada pantalla. No filtra Catálogos, Horarios, Celulares, Reglas, Bitácora, Administradores, Registro manual ni la ficha de la persona.
- Guía: `docs/Guia del sistema.md`, 1.1. Código: `src/asistencia/panel/empresa.py`. Pruebas: `tests/integracion/test_panel_empresa.py`.

## Historial

- **2026-12-21** Petición original: "quiero que pongas la opción de seleccionar la empresa, recuerda que es por empresa y no hay una sección de seleccionar una de las 3 empresas". Respuestas: selector arriba, fijo (opción recomendada); sí incluir "Todas las empresas".
