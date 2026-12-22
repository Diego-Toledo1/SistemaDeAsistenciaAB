---
tipo: traspaso
creada: "2026-12-21"
actualizado: "2026-12-21"
tags: [memoria, traspaso]
---

# Para quien continúe: preguntas y recordatorios

El proyecto cambió de responsable el 2026-12-21 ([[P-024 Traspaso del proyecto]]). Esta nota existe para que **cualquier asistente de IA** (Claude Code, Codex, Cursor u otro) que trabaje en el repositorio le pregunte al nuevo responsable lo que sigue abierto y le recuerde lo importante en el momento en que hace falta.

## Instrucciones para el asistente

1. **Al empezar cada sesión**, lee esta nota después de [[Estado actual]].
2. Busca en "Preguntas" las que digan `Respuesta: (sin respuesta)`. Haz **como máximo tres por sesión**, en el orden de la lista y en lenguaje sencillo, antes de empezar la tarea o al terminarla si la tarea es urgente. Si la tarea de hoy toca una pregunta, esa va primero.
3. Cuando respondan, escribe la respuesta y la fecha en la misma línea, marca la casilla y, si es un acuerdo, regístralo en [[Decisiones]] y en la petición. Si la respuesta cambia el comportamiento, actualiza `ESPECIFICACION.md`.
4. Si dicen "no sé" o "después", escribe `Respuesta: pospuesta (AAAA-MM-DD)` y no la repitas en esa sesión.
5. Cuando la tarea toque un tema de "Recordatorios", dilo **antes** de hacer el cambio, en una o dos líneas.
6. No guardes aquí contraseñas, llaves, credenciales ni datos personales de empleados ni del responsable (solo su rol).
7. Nada es oficial hasta que lo apruebe la dirección de la empresa: una respuesta del responsable técnico sobre una regla de negocio es provisional si no dice que la empresa la aprobó.

## Preguntas

### Sobre el traspaso (primera sesión)

- [ ] **Q-01** ¿Qué rol tienes en el proyecto y quién en la empresa aprueba ahora las reglas y los cambios? — Respuesta: (sin respuesta)
- [ ] **Q-02** ¿El repositorio ya se transfirió a una cuenta de la empresa o te dieron acceso? ¿Quién más debe tenerlo? (`docs/DEVSECOPS.md`, 3) — Respuesta: (sin respuesta)
- [ ] **Q-03** ¿Ya viste la integración continua en GitHub (pestaña Actions) y está en verde? — Respuesta: (sin respuesta)
- [ ] **Q-04** ¿Vas a trabajar con la memoria en Obsidian o solo con los archivos? (Funciona igual; Obsidian solo es más cómodo para leerla.) — Respuesta: (sin respuesta)

### Despliegue

- [ ] **Q-05** ¿Qué alternativa de despliegue eligió la empresa: A (Coolify), B (Compose en el repositorio) o C (VPN administrada)? (`docs/DESPLIEGUE.md`, 1.1) — Respuesta: (sin respuesta)
- [ ] **Q-06** ¿Ya está contratado el VPS en Vultr? ¿En qué región? — Respuesta: (sin respuesta)
- [ ] **Q-07** ¿Hay dominio propio para el certificado HTTPS? (Necesario en A y B; en C no.) — Respuesta: (sin respuesta)
- [ ] **Q-08** ¿Quién guarda la copia de `REPORTES_LLAVE` fuera del servidor? (Solo el nombre del rol, nunca la llave.) — Respuesta: (sin respuesta)
- [ ] **Q-09** ¿El Dell de la oficina sigue disponible para los respaldos nocturnos? — Respuesta: (sin respuesta)
- [ ] **Q-10** ¿Hay un VPS de prueba para ensayar el despliegue y la revisión de seguridad antes de producción? — Respuesta: (sin respuesta)

### Reglas de negocio (las decide la empresa)

- [ ] **Q-11** Turnos de noche, de 12 o de 24 horas y descansos distintos del domingo: ¿cuáles existen? Hoy **no** están soportados. Es lo más importante para guardias. → [[P-004 Faltas y retardos]] — Respuesta: (sin respuesta)
- [ ] **Q-12** ¿Cuántos retardos equivalen a una falta? → [[P-004 Faltas y retardos]] — Respuesta: (sin respuesta)
- [ ] **Q-13** Días festivos: ¿se trabajan? Hoy cuentan como descanso. → [[P-004 Faltas y retardos]] — Respuesta: (sin respuesta)
- [ ] **Q-14** ¿PIN para el empleado, sí o no? Hoy solo nombre escrito. → [[P-002 Identificación del empleado]] — Respuesta: (sin respuesta)
- [ ] **Q-15** ¿Se permite marcar la salida sin haber comido? Hoy no. → [[P-001 Registro de entrada, comida y salida]] — Respuesta: (sin respuesta)
- [ ] **Q-16** ¿Hay tope de días de vacaciones? Hoy no. — Respuesta: (sin respuesta)
- [ ] **Q-17** ¿Qué se hace con los registros al vencer el plazo de conservación (un año después de la baja)? → [[P-009 Conservación de documentos]] — Respuesta: (sin respuesta)

### Datos y piloto

- [ ] **Q-18** ¿Quién entrega los catálogos reales (zonas, ciudades, servicios, puestos con su zona horaria), los logos y la razón social de cada empresa? — Respuesta: (sin respuesta)
- [ ] **Q-19** ¿Está listo el aviso de privacidad? Es requisito antes de pedir la ubicación al personal real. — Respuesta: (sin respuesta)
- [ ] **Q-20** ¿Qué fecha de ingreso llevará cada persona en la importación real? Debe ser el día en que empieza a usarse el sistema, no su antigüedad. — Respuesta: (sin respuesta)
- [ ] **Q-21** ¿En qué puesto se hará el piloto, con cuántos celulares y quién acompaña a las personas mayores? — Respuesta: (sin respuesta)

## Recordatorios (decirlos cuando la tarea toque el tema)

- **Cualquier regla de negocio:** es configurable y provisional hasta que la apruebe la empresa. No la fijes en el código.
- **Checadas, correcciones, reglas, historiales, bitácora:** son de solo inserción. Nunca un `UPDATE` o `DELETE`; las correcciones van aparte, con autor y motivo.
- **Despliegue o servidor:** no toques producción (VPS, VPN, DNS) sin autorización explícita. Docker se salta el firewall: publica puertos solo en la IP de la VPN.
- **Secretos:** nunca en git, `memoria/`, documentos ni chats. Si uno se filtra, se cambia; borrarlo de git no basta.
- **Datos reales:** nunca en desarrollo; solo `sembrar_prueba`. Al importar el Excel real, la fecha de ingreso es la de arranque del sistema (Q-20).
- **Pantallas del empleado:** la gente es mayor; que no se pueda equivocar. Cambios de diseño del celular, con el usuario.
- **Panel:** la empresa se elige arriba (D-161); el filtro de cada pantalla ya no lleva empresa.
- **Pruebas:** no se debilitan ni se borran para que algo pase. Las de navegador no están en la integración continua: córrelas en local si tocas pantallas.
- **Dependencias:** cada actualización pasa por la integración continua; una vulnerabilidad no se ignora sin escribir por qué.
- **Rendimiento:** Inicio tarda unos 1.7 s con 1,000 empleados; si se vuelve lento, guardar el resultado unos minutos.

## Historial

- **2026-12-21** Nota creada con el traspaso (P-024). Preguntas tomadas de [[Pendientes]] y de `docs/DESPLIEGUE.md`.
