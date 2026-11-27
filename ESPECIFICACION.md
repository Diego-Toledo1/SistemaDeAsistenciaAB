# Registro de asistencia para personal de A&B Servicios de Seguridad Privada y Limpieza

Documento vivo de especificación. Estado: **borrador v0.5 (2026-11-27)**. Historial de cambios: `memoria/Decisiones.md`.
Marcas: ✅ decidido · ⏳ pendiente · 💡 propuesta por confirmar.

> **Importante:** el proyecto está en cambio constante. **Nada es oficial hasta que lo apruebe el jefe de la empresa.** "Decidido" (✅) significa acordado para avanzar, no aprobado. El diseño debe permitir cambiar reglas sin rehacer el sistema.

---

## 1. Usuarios

| Rol | Cantidad | Qué hace |
|---|---|---|
| Empleado (guardia / limpieza) | ~500 hoy, +1,000 el próximo año | Registra entrada, comida y salida |
| Administrador | 4 ✅ | Dashboard, correcciones, validación y exportación de reportes |

- ⏳ Supervisores por zona: no por ahora.

## 2. Acceso del empleado

- ✅ El celular **es del puesto y se comparte** entre varios empleados.
- ✅ Sin PIN por ahora (⏳ se evalúa después). Sin foto.
- ✅ El empleado **escribe su nombre completo a mano** y oprime "Continuar". **No se muestran sugerencias ni listas de nombres**, para que no toque por error el nombre de otra persona. (Puede cambiar después.)
- 💡 Reglas para reconocer el nombre escrito:
  - No importan mayúsculas, acentos, espacios de más ni el orden de las palabras ("perez lopez juan" = "Juan Pérez López").
  - Si no coincide con nadie: mensaje grande "No encontramos ese nombre, revísalo" y **no se registra nada**.
  - Si coincide: pantalla con **su nombre en grande** y el botón que le toca.
  - ✅ Homónimos (dos empleados con el mismo nombre completo), provisional (D-029): se desempata con el puesto del celular; si siguen empatados, mensaje "Pide ayuda al administrador" y no se registra nada.
- ✅ Un empleado puede checar en el celular de **otro puesto** (D-028): se registra con el puesto donde checó y queda la incidencia "checó fuera de su puesto".
- ✅ **Sin conexión no se registra** (D-030): mensaje grande "Sin conexión, no se registró, intenta otra vez".
- ✅ La búsqueda con sugerencias (filtro mientras escribes) es **solo para el panel administrativo**.
- La app se instala como ícono en la pantalla de inicio (PWA) y abre directo.
- La hora de cada registro la pone **el servidor**, nunca el celular.

## 3. Jornada y botones

- ✅ Jornada de **8 horas en total**, un solo tipo de turno.
- ✅ La hora de comida va **dentro** de las 8 h (8 h de presencia = 7 h de trabajo + 1 h de comida).

El empleado ve **un solo botón grande** que cambia según lo que toca:

```
[SIN ENTRADA] --ENTRADA--> [TRABAJANDO] --SALIR A COMER--> [EN COMIDA]
     --REGRESAR DE COMER--> [TRABAJANDO] --SALIDA--> [JORNADA TERMINADA]
```

- ✅ Desde TRABAJANDO solo aparece "Salir a comer"; la **salida se marca después de regresar de comer** (D-025). El servidor rechaza cualquier checada que no sea la que toca.
- ✅ Solo **turnos de día**: un horario no puede cruzar la medianoche (D-026).

Después de cada registro: confirmación grande con hora, sonido y vibración. Luego la pantalla vuelve a la búsqueda de nombre para el siguiente empleado.

### 3.1 Hora de comida (1 h obligatoria)

- ✅ **Regla B, registro + incidencia:** el empleado marca "Salir a comer" y "Regresar de comer", y puede regresar cuando quiera. Queda como **incidencia** en el reporte si comió **menos de 60 min**, **más de 60 min** o si **no marcó comida** en el día.
- Las incidencias de comida aparecen en la lista de anomalías de la verificación antes de exportar (7.1).
- ✅ **Sin tolerancia** en la comida: 59 o 61 min ya son incidencia. Configurable, con valor 0.
- La regla es configurable; A (bloqueo hasta los 60 min) y C (descuento automático de 1 h) quedan como alternativas.

## 4. Faltas y retardos ✅

Cada empleado tiene un **horario asignado** (hora de entrada y días de trabajo).

- ✅ **Tolerancia: 15 minutos.**
- ✅ **Descanso: solo domingo.** Días laborales: lunes a sábado.
- **Retardo:** entrada más de 15 minutos después de la hora asignada (entrada 07:00 → 07:15 a tiempo, 07:16 retardo).
- ✅ Los minutos se cuentan como se ven en el reloj, sin segundos: 07:15:59 es a tiempo; una comida de 12:00 a 13:00 son 60 min aunque haya segundos de diferencia (D-027).
- 💡 El día de la baja todavía cuenta como día del empleado; desde el día siguiente ya no genera faltas.
- **Falta:** día laboral (lunes a sábado) sin entrada registrada al cierre del día.
- **Salida faltante:** entrada sin salida al cierre → incidencia para revisión.
- ⏳ ¿Cuántos retardos equivalen a una falta, si aplica?
- ⏳ Días festivos oficiales: ¿se trabajan o cuentan como descanso?
- ⏳ Vacaciones, incapacidades y permisos: ¿el administrador los captura para que no cuenten como falta?
- Tolerancia, días laborales y festivos quedan **configurables** desde el panel (no fijos en el código).

## 5. Organización

✅ Jerarquía (los catálogos los proporciona la empresa después ⏳):

```
Estado ─┐
Empresa → Servicio → Puesto → Empleado
```

- Cada celular queda vinculado a un **puesto**.
- ⏳ Definir exactamente qué es "zona" (¿un estado, una región, un grupo de puestos?).
- ✅ Empresa y Servicio son **dos niveles** (D-024, provisional hasta recibir los catálogos). El puesto pertenece a un servicio y a un estado, y tiene su zona horaria.
- Datos del empleado: nombre completo, tipo (guardia / limpieza), puesto, horario, fecha de alta, fecha de baja. Activo = sin baja o con baja posterior a la fecha consultada.
- Los cambios de horario y de reglas se guardan con fecha de vigencia: no recalculan los días anteriores.

## 6. Dashboard del administrador

- Lista de **todos** los guardias y del personal de limpieza.
- Filtros: nombre, zona, día, mes (y estado / empresa / puesto).
- Indicadores del día: presentes, en comida, retardos, faltas, salidas faltantes.
- Correcciones: **nunca se borra el registro original**; la corrección se guarda aparte con autor, fecha y motivo.

## 7. Reportes

- ✅ Formatos: **Excel (.xlsx)** y **PDF**, cifrados con **AES-256** (cifrado nativo de Office y de PDF; se abren con contraseña en Excel/Acrobat).
- ✅ Un archivo **por zona, por empresa y por estado**.
- ✅ Reporte **mensual automático** (se genera el día 1 con el mes anterior y queda "Pendiente de validación") + exportación manual.
- ✅ Contraseña **una por mes**, generada por el sistema. Se muestra al administrador para que la guarde en un lugar seguro fuera del sistema.
  - 💡 El sistema **no guarda** la contraseña en texto plano. Si se pierde, los archivos ya exportados no se pueden abrir, pero se pueden volver a generar desde los datos mientras sigan dentro del periodo de conservación.
- ✅ Incluye ubicación de cada registro (⏳ formato exacto).
- ⏳ Plantilla y logos (los proporciona la empresa).

### 7.1 Verificación obligatoria antes de exportar ✅

Aplica a la exportación manual y al reporte automático:

1. Vista previa completa del documento.
2. Lista de **anomalías** al inicio (faltas, retardos, salidas faltantes, comida incompleta). Cada una se marca como "Revisada" o "Corregir".
3. El botón de exportar se activa solo cuando: se recorrió el documento hasta el final **y** pasaron mínimo **60 segundos** **y** todas las anomalías están revisadas.
4. Pregunta final: "¿Está seguro de que el formato es correcto?" → **Sí**: exporta · **No**: abre la edición.
5. Queda en bitácora: quién validó, cuándo, cuánto tiempo y qué corrigió.

## 8. Conservación de documentos ✅

- Los reportes se guardan desde el primer registro del empleado hasta **1 año después de su baja** (coincide con los arts. 804 y 805 de la LFT).
- El sistema calcula la fecha límite de cada documento con la fecha de baja del empleado.
- ⏳ Al vencer: ¿se elimina o solo se archiva?
- ⏳ Ubicación del almacenamiento: local en el servidor, nube, o ambos.

## 9. Integridad

- Registros de checada **solo de inserción** (no se editan ni se borran).
- Cada registro lleva hora del servidor, celular/puesto y ubicación (si hay permiso).
- Bitácora de auditoría de todas las acciones de los administradores.

## 10. Infraestructura

- ✅ El sistema se aloja en un **VPS en la nube** (pagado por la empresa), no en el servidor de la oficina.
- 💡 Tamaño del VPS: 4 vCPU, 8 GB RAM, 80–160 GB SSD (sobra para 1,000+ empleados, con margen para Coolify).
- ✅ Proveedor: **Vultr** (lo contrata la empresa; 💡 centro de datos en Ciudad de México).
- 💡 Ubuntu Server 24.04 LTS + Docker Compose.
- 💡 **Coolify** (instalado en el mismo VPS) para desplegar y actualizar el sistema, con certificados y respaldos de la base de datos. Su panel solo se abre por la VPN.
- ✅ Requisito: **solo los dispositivos de A&B pueden llegar al sistema.** El sistema no debe ser visible para nadie más.
- ✅ VPN **WireGuard**, con el Dell de la oficina conectado para dar acceso desde la oficina.
- ✅ El servidor WireGuard corre **en el VPS**, junto al sistema. El Dell se conecta como un dispositivo más.
- 💡 Administración de la VPN con **wg-easy** (panel web que genera un código QR por dispositivo):
  - Celulares: app WireGuard con "VPN siempre activa". Solo el tráfico hacia el sistema pasa por la VPN; el resto del internet del celular no se toca.
  - Computadoras de los administradores: cliente WireGuard instalado. "Cualquier computadora" = cualquier computadora **que tenga su llave VPN**.
  - Firewall del VPS: desde internet solo queda abierto el puerto de WireGuard (UDP), que no responde a quien no tenga llave. El sistema, Coolify, wg-easy y SSH solo escuchan dentro de la VPN.
  - Si se pierde un celular, se revoca su llave desde wg-easy.
  - Alternativa de pago: Tailscale o NetBird (más funciones de administración, costo por dispositivo).
- 💡 El **Dell PowerEdge** de la oficina (32 GB RAM, 2 TB) se reutiliza como **destino de respaldos**: cada noche descarga por la VPN una copia de la base de datos y de los reportes.
- Además, en el propio sistema: cada celular se **activa** una vez con un código del administrador (por ahora desde el admin de Django, D-031); los administradores entran con usuario, contraseña y segundo factor.
- 💡 UPS (no-break) y respaldos automáticos diarios **fuera del servidor**.
- 💡 Stack: Django 5.2 LTS + PostgreSQL 17 + PWA. Fase 1 implementada: modelos, reglas configurables y lógica de dominio (ver `README.md`).

## 11. Pendientes

1. Retardos→falta, días festivos, vacaciones / incapacidades / permisos.
2. Catálogos: estados, empresas / servicios, puestos, empleados.
3. Definición de "zona".
4. PIN (sí / no). Homónimos: solución provisional en D-029, falta la decisión de la empresa.
5. Plantilla del reporte, logos y formato de la ubicación.
6. Almacenamiento de reportes (local / nube) y qué pasa al vencer el plazo.
7. Zona horaria de cada puesto (va en los catálogos).
8. Dominio propio para el certificado HTTPS.
9. **Aprobación del jefe de la empresa** sobre todo lo anterior.
