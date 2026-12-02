---
tipo: sesion
numero: 5
fecha: "2026-12-01"
donde: Claude Code (terminal)
---

# S05: Definición y diseño del panel

## Qué se hizo

- Commit y subida de las notas de S04 (`b687547`), con autorización.
- Análisis de la propuesta del usuario (`dashboard.txt`) y registro de sus respuestas.
- Diseño navegable `diseno/panel-administrador.html`, sin conexión al sistema. Sin código de la aplicación.
- Se agregan al diseño las tres empresas, vacaciones, revocar celulares y, en `diseno/pantallas-empleado.html`, el botón de duda.

- Diseño aprobado y subido (`32493fd`).
- Parte 1 programada (sin commit): empresas, zonas y ciudades, datos del empleado, vacaciones y `sembrar_prueba`.

## Verificación

- Parte 1, revisión independiente: 1 alta (los datos inventados podían correr en producción porque `manage.py` usaba desarrollo por omisión), 2 medias (regla no pedida contra D-081; vacaciones fuera del periodo al mover la baja) y 5 bajas. Corregidas, con prueba; una baja (N+1) no se sostuvo al revisarla.
- Parte 1 tras las correcciones: pytest 518/518; navegador 267 sin fallos; ruff y mypy sin errores; mutaciones detectadas salvo dos explicadas (una consulta fija y el lote de memoria).
- Parte 1, primera corrida: pytest 497/497 en Docker; navegador 267 sin fallos; ruff y mypy (caché limpia) sin errores; 14 mutaciones detectadas; migraciones de ida, vuelta y con datos previos probadas en base temporal.

- Navegador local (Chromium): 517 comprobaciones sin fallos en 375, 820 y 1366 px, modos claro y oscuro, y flujos de registro manual, corrección, vacaciones, dudas, incidencias y celulares. Verificador de interfaz en Inicio y Asistencia.
- Paleta validada en ambos modos; con etiquetas, porque algunos pares quedan cerca del mínimo.
- No se ejecutaron las pruebas de la aplicación: su código no cambió. Sin probar en celular real ni con lector de pantalla.

## Decisiones

- D-057 a D-082.

## Peticiones tocadas

- [[P-005 Dashboard del administrador]], [[P-018 Propuesta de paneles RH y supervisor]] (nueva), [[P-006 Exportación cifrada Excel y PDF]], [[P-017 Registro manual desde el panel]]

## Dónde se quedó

- Parte 1 revisada, corregida y subida a GitHub (`56b0823`, 2026-12-02).
- Parte 2 programada, revisada dos veces y subida a GitHub (2026-12-02): cálculo del día para todo el personal.
- Parte 2, revisión independiente: 2 altas (una corrección en conflicto detenía el cálculo de todos; el mismo día cambiaba según el rango consultado), 3 medias (estados contradictorios con vacaciones o salida sin entrada; falta y retardo fuera del periodo laboral; un ajuste posterior a un registro manual se ignoraba) y 6 bajas. Corregidas, cada una con prueba que falla sin la corrección.
- Parte 2, segunda revisión independiente (pedida por el usuario): las 11 correcciones confirmadas; 1 media (una checada original podía quedar oculta sin aviso al chocar con un registro manual) y 4 bajas (consulta sin índice, día fuera del periodo pedía horario, se perdía "fuera de puesto", corrección con empleado equivocado). Corregidas, cada una con prueba que falla sin la corrección.
- Parte 2 final: pytest 580/580; navegador 267; ruff y mypy sin errores; 1,000 empleados con 90 días de historial: día 0.17 s, mes 2.36 s.
- Parte 2 tras la primera corrección: pytest 572/572; navegador 267; ruff y mypy sin errores; 1,000 empleados: día 0.16 s y mes 2.18 s, sin errores.

## Qué faltó

- Preguntas abiertas en [[Pendientes]]; semillas en la base.

## Próxima sesión

- Aplicar los cambios que pida el usuario y, con su aprobación, planear la programación.
