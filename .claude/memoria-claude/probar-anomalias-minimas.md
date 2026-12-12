---
name: probar-anomalias-minimas
description: "En cada parte, probar anomalías mínimas de captura (doble envío, registro distinto, números en lugar de letras, formatos raros)"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 8415f81b-0153-45e1-be3f-521b8bf8b017
  modified: 2026-12-05T03:31:45.512Z
---

En cada formulario o acción nueva, escribir pruebas de anomalías aunque sean mínimas: doble o triple envío, el mismo registro con otro dato (otra hora, otro puesto), números en lugar de letras, espacios, signos o caracteres invisibles, textos demasiado largos, formatos de fecha y hora distintos, datos manipulados (ids, versión, campos de más) y regresos a sitios externos.

**Why:** el usuario lo pidió el 2026-12-03 ("aunque sean mínimas sí requiero que sean probadas ahorita"); los empleados y administradores pueden equivocarse de muchas formas y los registros tienen valor legal.

**How to apply:** incluir la batería en la misma parte, antes de la revisión independiente, y reportar cuántas se agregaron. Relacionado: [[proyecto-en-cambio-constante]].
