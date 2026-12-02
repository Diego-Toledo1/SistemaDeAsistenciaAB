---
tipo: sesion
numero: 6
fecha: "2026-12-02"
donde: Claude Code (terminal)
---

# S06: Panel, parte 3 (base del panel)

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

## Decisiones

- D-089: 404 del panel para quien no es administrador o no ha puesto su contraseña.

## Peticiones tocadas

- [[P-018 Propuesta de paneles RH y supervisor]]

## Dónde se quedó

- Parte 3 confirmada en git y subida a GitHub (autorizado por el usuario).

## Qué faltó

- Confirmar con el usuario si basta entrar por el admin y abrir `/panel/`, o si quiere un enlace o una entrada propia (D-089).

## Próxima sesión

- Panel, parte 4 (Inicio con el personal del día), con autorización.
