---
tipo: peticion
id: P-017
estado: hecha
creada: 2026-11-30
actualizada: 2026-12-04
aprobado_jefe: false
---

# P-017: Registro manual desde el panel

## Versión vigente

- El administrador puede registrar desde el panel, de forma manual, la hora de un guardia.
- Esos registros quedan guardados y aparecen en los reportes, con su zona.
- Pide empleado, puesto, fecha, tipo, hora y motivo; muestra los datos del empleado y lleva ubicación en texto (D-067).
- **Requisito firme del usuario: no se cuestiona.**
- Se diseña junto con el panel: [[P-005 Dashboard del administrador]].

## Base técnica existente

- El modelo `Correccion` con la acción `AGREGAR` ya admite agregar una checada con autor, fecha y motivo, conforme a las reglas de integridad del proyecto.
- Falta relacionarlo con el puesto y la zona para los reportes.

## Historial

- **2026-11-30** Petición original: en el panel administrativo, el administrador debe poder registrar la hora del guardia de forma manual, y que esos registros queden con su zona en los reportes.
- **2026-12-01** Se definen los campos (D-067).
- **2026-12-03** Programado en la parte 5b del panel (D-097): pantalla propia con confirmación y datos de la persona; guarda puesto, zona, fuera de puesto y ubicación; se corrige desde "Corregir". Revisión independiente (D-098): 1 alta, 2 medias, 4 bajas, corregidas 6; batería de anomalías pedida por el usuario. pytest 837/837, navegador 267 + panel 251. Commit y subida autorizados por el usuario ("cuando termine la revisión haz el commit y súbelo"). La ubicación usa puesto, servicio y ciudad hasta que exista la dirección del puesto (parte 7).
- **2026-12-04** Hecha en desarrollo y en GitHub (`02bba77`); falta la aprobación del jefe y sus respuestas (D-098).
