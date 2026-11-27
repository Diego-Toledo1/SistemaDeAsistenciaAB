---
tipo: peticion
id: P-002
estado: definida
creada: 2026-11-26
actualizada: 2026-11-27
aprobado_jefe: false
---

# P-002: Identificación del empleado

## Versión vigente

- El celular es **del puesto** y lo comparten varios empleados.
- El empleado **escribe su nombre completo a mano** y oprime "Continuar". **Sin sugerencias ni listas de nombres.**
- Se reconoce el nombre sin importar mayúsculas, acentos, espacios de más ni el orden de las palabras.
- Si no coincide: mensaje grande "No encontramos ese nombre, revísalo" y no se registra nada.
- Si coincide: su nombre en grande y el botón que le toca.
- Sin PIN por ahora. Sin foto.
- Pendiente: homónimos (propuesta: desempatar con el puesto del celular) y PIN (se evaluará).

## Historial

- **2026-11-26** Petición original: entrar con un PIN asignado. El usuario pide evaluar algo mejor, porque los empleados son gente mayor y el PIN puede ser tedioso.
- **2026-11-26** Claude propone celular vinculado (si es personal) o lista del puesto + PIN (si es compartido).
- **2026-11-27** Cambio: el celular es compartido. Se decide escribir el nombre y oprimir el botón; Claude propone sugerencias desde la 3.ª letra.
- **2026-11-27** Cambio: **sin sugerencias**, nombre escrito a mano (motivo: con una lista podría tocar el nombre de otra persona). El filtro con sugerencias queda solo para el panel administrativo. El PIN queda pendiente de evaluar.
