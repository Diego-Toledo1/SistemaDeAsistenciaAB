---
tipo: peticion
id: P-021
estado: hecha
creada: "2026-12-10"
actualizada: "2026-12-21"
aprobado_jefe: false
---

# P-021: Diseño visual profesional al final

## Versión vigente

- Cuando esté terminada toda la lógica del sistema (backend y reglas), se hace una etapa de **diseño visual** para que el panel (y lo que haga falta) se vea profesional: colores y las partes que hoy se ven mal.
- Se conserva la distribución de la información, que al usuario le gusta.
- Se trabaja con `frontend-design` y `senior-frontend` ([[Manual de skills del dashboard]]). La regla de D-069 (blanco y grises con modo claro y oscuro) se revisa en esa etapa con el usuario.
- Mientras tanto, las partes nuevas siguen el diseño actual.
- **Aprobado por el usuario el 2026-12-21 (D-162):** barra lateral azul de uniforme (#1e2b4a) con sello "A&B" y marca roja en la sección actual; base blanca y gris (D-069 se conserva en el contenido); colores de estado apagados y armónicos; cajas con borde fino sin sombra; números de Resúmenes en cuadrícula; gráficas con líneas guía y barras delgadas; filas en cero atenuadas; tabla de checadas compacta (horas y botones en una línea). Solo CSS y dos plantillas (`base.html`, `_barras.html`); la distribución no cambia. 1821 pruebas y navegador 360 + 1037 sin fallos.

## Historial

- **2026-12-10** Petición original: "al final, cuando quede la lógica del back y esté toda la lógica del sistema, trabajemos el diseño visual y que quede de forma profesional, porque todavía algunas partes y los colores se ven mal". Le gusta la distribución de la información; no le gustan los colores.
- **2026-12-14** Agregado: al usuario no le convencen el diseño de las gráficas, la distribución y los colores del panel (vistos en Resúmenes); se atiende en esta etapa (D-154).
- **2026-12-17** Cambio: antes al final del proyecto, ahora antes de preparar el despliegue. Pidió "mejora la interfaz del dashboard para que tenga coherencia, aprovecha espacios vacíos y aprovecha todas las skills". Claude revisó 14 pantallas (escritorio y celular) y presentó un diagnóstico y una propuesta por fases; espera aprobación (D-056).
- **2026-12-21** Autorizado: "antes de eso [traspaso], mejora el diseño visual, trabájalo y muéstramelo antes de hacer eso". Claude trabaja el diseño y lo muestra; el traspaso espera su visto bueno.
- **2026-12-21** Claude aplicó la propuesta en la demo local y la mostró con capturas antes y después; espera aprobación para hacer commit y seguir con el traspaso (P-024).
- **2026-12-21** El usuario aprueba el diseño ("sí, haz el commit, súbelo") y pide antes el selector de empresa (P-025).
