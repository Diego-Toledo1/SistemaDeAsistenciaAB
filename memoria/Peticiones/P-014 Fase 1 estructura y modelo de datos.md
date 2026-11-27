---
tipo: peticion
id: P-014
estado: en-desarrollo
creada: 2026-11-27
actualizada: 2026-11-27
aprobado_jefe: false
---

# P-014: Fase 1, estructura del proyecto y modelo de datos

## Versión vigente

- Repositorio git con `.gitignore` (incluye `.env`). Falta decidir qué pasa con `.obsidian/` y `memoria/` en git.
- Django + PostgreSQL con Docker Compose para desarrollo local, `.env.example` sin secretos, pruebas, linter y verificación de tipos.
- Modelo de datos: Estado, Empresa / Servicio, Puesto (con zona horaria), Empleado (alta, baja, horario), dispositivo del puesto, checada (solo inserción), corrección auditada, configuración de reglas, bitácora.
- Lógica de dominio pura (sin BD ni HTTP): siguiente botón, retardo, falta e incidencias de comida, con pruebas en los bordes.
- Fuera de alcance: PWA, panel del administrador, exportación, despliegue en Vultr.
- Claude muestra el plan y espera la aprobación antes de crear archivos.

## Historial

- **2026-11-27** Petición original: arrancar la Fase 1 según `INICIO_CLAUDE_CODE.md` (sección "Fase 1"). Claude presenta el plan y las preguntas abiertas.
- **2026-11-27** Respuestas del usuario: `memoria/` en git y `.obsidian/` fuera (D-023); Empresa y Servicio en dos niveles, provisional (D-024); un solo botón, comida antes de salida (D-025); solo turnos de día (D-026). Plan aprobado; empieza la implementación.
