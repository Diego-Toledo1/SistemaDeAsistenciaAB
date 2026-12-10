---
tipo: peticion
id: P-007
estado: en-desarrollo
creada: 2026-11-26
actualizada: 2026-12-10
aprobado_jefe: false
---

# P-007: Verificación obligatoria antes de exportar

## Versión vigente

1. Vista previa completa del documento.
2. Lista de anomalías al inicio (faltas, retardos, salidas faltantes, comida incompleta); cada una se marca como "Revisada" o "Corregir".
3. El botón de exportar se activa solo cuando: se recorrió el documento hasta el final **y** pasaron mínimo 60 s **y** todas las anomalías están revisadas.
4. Pregunta final: "¿Está seguro de que el formato es correcto?" → Sí: exporta · No: abre la edición.
5. Bitácora: quién validó, cuándo, cuánto tiempo y qué corrigió.
6. (D-139) "Revisada" por persona; lo revisado en Incidencias cuenta; si el reporte cambia, se conservan las marcas válidas y se reinician los 60 s y el recorrido.

## Historial

- **2026-11-26** Petición original: nadie puede exportar sin verificar. Aviso + 1 min + detectar que baja con el cursor por el documento; después del minuto pregunta si es correcto o lo lleva a editar.
- **2026-11-26** Claude propone reforzarla con la lista de anomalías y la bitácora (el scroll solo prueba que bajó, no que leyó).
- **2026-12-10** El usuario elige: marcar por persona (antes: cada anomalía), lo revisado en Incidencias cuenta, y si el reporte cambia se conservan las marcas (D-139). Construida la parte 9b (ver [[ESPECIFICACION]] 7.1).
