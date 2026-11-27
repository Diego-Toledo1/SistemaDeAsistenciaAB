---
tipo: contexto
actualizado: 2026-11-27
---

# Contexto del proyecto

## Qué es

Sistema web **"Registro de asistencia para personal de A&B Servicios de Seguridad Privada y Limpieza"**. Registra entrada, salida y hora de comida de guardias y personal de limpieza desde celulares que da la empresa, y genera reportes mensuales cifrados para los administradores.

- Escala: ~500 empleados hoy, **más de 1,000** el próximo año, en varios estados de México.
- Usuarios: empleados (guardias y limpieza) y **4 administradores**.
- Detalle funcional: [[ESPECIFICACION]].

## Personas

- **Usuario (quien lleva el proyecto):** trabaja en A&B, define los requisitos y se los consulta a la empresa.
- **Jefe de la empresa:** aprueba. **Nada es oficial hasta que él lo apruebe.**
- **Empleados:** en su mayoría gente mayor, con poca experiencia en tecnología. **Prioridad del diseño: que se equivoquen lo menos posible.**

## Principios del proyecto

1. **Cambio constante:** los requisitos cambian seguido, así que las reglas de negocio (tolerancia, días laborales, regla de comida, forma de identificarse) van **configurables**, no fijas en el código.
2. **Mínimo error para el empleado:** un botón grande que cambia según lo que toca y confirmaciones claras.
3. **Integridad:** los registros no se editan ni se borran; las correcciones quedan aparte, auditadas. La hora la pone el servidor.
4. **Privacidad:** el sistema solo es accesible por VPN. No se expone a internet.
5. **Legal:** se conservan los registros durante la relación laboral y 1 año después de la baja (LFT arts. 804 y 805).

## Infraestructura (ver [[P-010 Infraestructura y acceso privado]])

- VPS en **Vultr** (lo contrata la empresa), Ubuntu Server 24.04 LTS, Docker Compose, Coolify.
- VPN **WireGuard con el servidor en el VPS** (administrada con wg-easy). Celulares y computadoras de los administradores con su llave.
- **Dell PowerEdge** torre de la oficina (32 GB RAM, 2 TB): conectado a la VPN como un dispositivo más; acceso desde la oficina y destino de respaldos.

## Stack propuesto

Django + PostgreSQL + PWA (frontend del celular). Excel cifrado con el cifrado nativo de Office (AES-256) y PDF con AES-256.

## Forma de trabajo

- **Chat de Claude Desktop:** definición, documentos `.md` y skills.
- **Claude Code en la terminal:** desarrollo del código.
- **Esta memoria en Obsidian:** puente entre las dos; la lee y escribe la skill `memoria-obsidian`.
- El vault de Obsidian es la **misma carpeta del proyecto**: `/home/asta/AB_SISTEMAWEB_DE_ASISTENCIA`.
