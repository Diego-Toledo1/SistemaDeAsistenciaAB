---
tipo: pendientes
actualizado: 2026-11-27
---

# Pendientes

Lo que se resuelve se marca `[x]` con la fecha y se deja aquí hasta la siguiente sesión; después se puede borrar (queda registrado en [[Decisiones]]).

## Esperando respuesta del usuario o de la empresa

- [x] Regla de comida (2026-11-27: opción B, D-020). → [[P-003 Hora de comida obligatoria]]
- [x] Comida de más de 60 min (2026-11-27: sí es incidencia, D-021). → [[P-003 Hora de comida obligatoria]]
- [x] Tolerancia en la hora de comida (2026-11-27: sin tolerancia, D-022). → [[P-003 Hora de comida obligatoria]]
- [x] Dónde vive el servidor WireGuard (2026-11-27: en el VPS, D-018). → [[P-010 Infraestructura y acceso privado]]
- [ ] ¿Cuántos retardos equivalen a una falta? → [[P-004 Faltas y retardos]]
- [ ] Días festivos: ¿se trabajan? → [[P-004 Faltas y retardos]]
- [ ] Vacaciones, incapacidades y permisos: ¿los captura el administrador? → [[P-004 Faltas y retardos]]
- [ ] Homónimos: qué hacer si dos empleados tienen el mismo nombre completo (provisional: D-029, desempate por puesto). → [[P-002 Identificación del empleado]]
- [ ] PIN: sí o no. → [[P-002 Identificación del empleado]]
- [ ] Catálogos: estados, empresas / servicios, puestos, empleados. → [[P-005 Dashboard del administrador]]
- [ ] Definición exacta de "zona".
- [ ] Plantilla del reporte, logos y formato de la ubicación. → [[P-006 Exportación cifrada Excel y PDF]], [[P-012 Ubicación en el reporte]]
- [ ] Almacenamiento de reportes (local / nube) y qué pasa al vencer el plazo. → [[P-009 Conservación de documentos]]
- [ ] Zona horaria de cada puesto: México tiene varias y los retardos se calculan en la hora local del puesto. Va en los catálogos. → [[P-004 Faltas y retardos]]
- [ ] Dominio propio para el certificado HTTPS (la PWA exige HTTPS aun dentro de la VPN). → [[P-010 Infraestructura y acceso privado]]
- [ ] ¿El día de la baja cuenta como día laboral del empleado? (supuesto actual: sí). → [[P-004 Faltas y retardos]]
- [ ] ¿Se permite marcar la salida sin haber comido? (hoy no, D-025). → [[P-001 Registro de entrada, comida y salida]]
- [ ] Aprobación del jefe de todo lo anterior.

## Tareas técnicas

- [ ] Contratar el VPS en Vultr (usuario / empresa).
- [x] Inicializar el repositorio git del proyecto (2026-11-27, sin commits todavía).
- [x] Fase 1: pruebas de integración con Docker (2026-11-27, 98/98 tras corregir la prueba del TRUNCATE).
- [x] (2026-11-27, `--ds` en `addopts`) pytest en Docker usaba `config.settings.dev` en vez de `config.settings.test` (la variable de entorno del compose tiene prioridad). → [[P-014 Fase 1 estructura y modelo de datos]] → [[P-014 Fase 1 estructura y modelo de datos]]
- [x] Habilitar Docker para el usuario (2026-11-27; grupo ya aplicado).
- [x] Primer commit (2026-11-27, `35ee155`).
- [ ] Fase 2: plan aprobado (2026-11-27) y parte 1 (dominio) hecha; faltan las partes 2 a 7. → [[P-015 Fase 2 celular del puesto]]
- [x] Repositorio remoto privado en GitHub (2026-11-27, `Diego-Toledo1/SistemaDeAsistenciaAB`).
- [ ] Segundo factor para los administradores en el admin de Django (la especificación lo pide). → [[P-015 Fase 2 celular del puesto]]
