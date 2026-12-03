---
tipo: sesion
numero: 6
fecha: "2026-12-02"
donde: Claude Code (terminal)
---

# S06: Panel, partes 3 y 4

## Qué se hizo

- Se retomó tras un apagado de la laptop: la parte 3 estaba escrita sin commit y sin registro en la memoria.
- Verificación inicial: pytest 599/599, navegador sin fallos, ruff y mypy sin errores.
- Corregido en las capturas: el menú lateral cortaba "Próximamente" en escritorio; el mes salía con mayúscula. Prueba de desborde del menú, comprobada con el CSS anterior.
- Revisión independiente (autorizada por el usuario): sin bypass de autorización, open redirect ni CSRF. Hallazgos corregidos:
  - Medio: el panel revelaba la ruta del admin a un anónimo; ahora 404 (D-089).
  - Medio: cada visita al panel alargaba la sesión con solo contraseña; el regreso se guarda una sola vez.
  - Bajo: un anónimo creaba una sesión por visita (resuelto con el 404).
  - Bajo: con código de respaldo o al configurar la app quedaba un regreso pendiente; ahora se descarta.
  - Notas: pruebas de barra invertida y punto y coma; fondo inerte con el menú del celular abierto; estilo de foco sin efecto quitado.
- Pruebas nuevas comprobadas con mutaciones (cada una falla sin su arreglo).
- Verificación final: pytest 603/603, navegador 267 + panel 41, ruff y mypy sin errores, `manage.py check` sin problemas.
- Especificación a v0.8 (acceso al panel).
- Parte 3 confirmada en git (`c26bc35`) y subida a GitHub.
- D-089 confirmada por el usuario. Parte 4 autorizada y escrita:
  - `panel/consultas.py` (filtros validados, búsqueda por nombre, cálculo agrupado por zona horaria, horarios vigentes) y `panel/presentacion.py` (textos, horas, barra de jornada y gráficas).
  - Pantallas: Inicio, Empleados, panel del empleado y Asistencia. Gráficas en SVG con colores por clase (la CSP no permite estilos incrustados).
  - Botones de partes posteriores (registro manual, vacaciones, corregir, mensajes, incidencias) sin mostrar.
  - Corregido al revisar capturas: "Aún no" en la entrada de quien ya está "Sin entrada" (ahora "Sin registro"); color propio para "No se pudo calcular"; porcentaje "0%"; barras apiladas en celular.
  - Verificación: pytest 676/676, navegador 267 + panel 146, ruff y mypy sin errores. Medición con 1,000 empleados: Inicio 1.7 s, Asistencia 0.5 s, Empleados 0.07 s, ficha 0.02 s.
  - Especificación: sección del panel con la parte 4.
- La revisión independiente de la parte 4 no se completó: se cayó el internet (dos intentos); se detuvo al cerrar la sesión.

## Decisiones

- D-089: 404 del panel para quien no es administrador o no ha puesto su contraseña (confirmada por el usuario).

## Peticiones tocadas

- [[P-018 Propuesta de paneles RH y supervisor]]

## Dónde se quedó

- Parte 3 en GitHub (`c26bc35`).
- Parte 4 escrita y probada, **sin commit**: los cambios están solo en la carpeta local (`git status`).

## Qué faltó

- Revisión independiente de la parte 4 (se cayó el internet).
- Commit y subida de la parte 4 (requieren la revisión y la autorización del usuario).

## Próxima sesión

1. Volver a lanzar la revisión independiente de la parte 4 y corregir sus hallazgos.
2. Repetir pytest, ruff, mypy y la prueba de navegador.
3. Con autorización: commit y subida. Después, parte 5 (registro manual, correcciones, incidencias y vacaciones).
