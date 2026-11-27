---
tipo: peticion
id: P-001
estado: definida
creada: 2026-11-26
actualizada: 2026-11-27
aprobado_jefe: false
---

# P-001: Registro de entrada, comida y salida

## Versión vigente

- El empleado solo ve el nombre del sistema y los botones para registrar.
- **Un solo botón grande** que cambia según lo que toca: ENTRADA → SALIR A COMER → REGRESAR DE COMER → SALIDA.
- Confirmación grande con la hora, sonido y vibración; luego la pantalla vuelve al inicio para el siguiente empleado.
- La hora la pone el servidor. Los registros no se editan ni se borran.
- Se instala como ícono en el celular (PWA).

Relacionadas: [[P-002 Identificación del empleado]], [[P-003 Hora de comida obligatoria]]

## Historial

- **2026-11-26** Petición original: registrar hora de entrada, hora de salida y hora de comida obligatoria (1 h), con una interfaz simple.
- **2026-11-26** Se propone el botón único que cambia de estado para reducir errores.
- **2026-11-27** Se confirma un solo botón por estado; desde TRABAJANDO solo se ofrece "Salir a comer" hasta que regresa, y después "Salida" (D-025). La salida sin comida no se puede marcar por ahora.
