---
tipo: sesion
numero: 13
fecha: "2026-12-14"
donde: Claude Code (terminal, Linux / Omarchy)
---

# S13: Pruebas de navegador sin antipatrones

## Qué se hizo

- El usuario no migró a Windows: se sigue en Linux (Omarchy). Se quitó de [[Estado actual]] la lista de comprobación de Windows.
- `tests/navegador/pantallas.cjs` (celular): sin esperas fijas.
  - La espera de 850 ms antes de tocar se cambió por la condición "terminó la calma" (clase `calma` de `#vista` y sin botón deshabilitado).
  - Los dobles toques, los toques seguidos, la pulsación que cruza el cambio de pantalla y el Enter repetido usan reloj simulado detenido, en un contexto aparte (el reloj vale para todo el contexto), y respuestas retenidas hasta que la prueba las suelta.
  - Cada caso cierra con un toque válido que debe registrar exactamente una vez: así se demuestra que los toques anteriores no enviaron nada.
  - Toques repetidos sin VPN: una petición "barrera" en lugar de 150 ms entre toques.
  - Color exacto de la alerta cambiado por "el fondo es la variable `--aviso` de la hoja de estilos".
- `tests/navegador/panel.cjs` (panel): sin esperas fijas.
  - Capturas con `animations: "disabled"`.
  - Cuenta regresiva, Esc y aviso de suspendido con condiciones; si no llegan, cuentan como fallo con el motivo.
  - "Saltar al final no cuenta": se espera a que el navegador dibuje 3 veces y se cuentan los envíos.
  - Modo claro / oscuro por luminancia y contraste WCAG en vez de `rgb(...)` exacto. Gráficas: el relleno no es el que SVG pone sin hoja de estilos.
  - Después de "Salir" ya no se descartan errores en bloque: se apartan solo los dos avisos exactos de la página 404 de desarrollo.
- Demo levantada en http://localhost:8000 para que el usuario revise el panel.

## Verificaciones

- Referencia antes de los cambios: 352 + 959, 0 fallos (8 min 28 s).
- Con los cambios, dos corridas seguidas: 360 + 960, 0 fallos en ambas (6 min 42 s cada una). Hay más comprobaciones por los cierres agregados.

## Decisiones

- D-152: el usuario confirma la plantilla de importación por Excel; le gusta el panel en la demo.

## Peticiones tocadas

- [[P-022 Importar empleados desde Excel]]: plantilla confirmada por el usuario.

## Dónde se quedó

- Pruebas y memoria en commit y en GitHub (autorizado por el usuario).
- El usuario no puede exportar en la demo: falta `REPORTES_LLAVE` en el `.env` local.

## Qué faltó

- Probar la página 404 de "Salir" con DEBUG=False (pendiente nuevo).

## Próxima sesión

1. Resúmenes visuales mensual y semanal en el panel (D-146).
