# Cómo contribuir

Para cualquier persona (o asistente de IA) que cambie este repositorio. El contexto completo está en `docs/TRASPASO.md`; la forma de revisar y operar, en `docs/DEVSECOPS.md`.

## Antes de programar

1. Lee la petición en `memoria/Peticiones/` y la sección de `ESPECIFICACION.md` que toca. Si no existe la petición, créala (plantilla en `memoria/Plantillas/`).
2. Si es una operación nueva del panel, escribe primero su sección en `docs/Guia del sistema.md`: para qué, cómo, lógica, qué bloquea, qué registra.
3. Si el cambio altera una regla de negocio, confirma que la empresa la aprobó o que queda configurable y provisional.

## Al programar

- Rama por cambio; commits pequeños con el número de decisión (`D-163`).
- Reglas de negocio en `src/asistencia/dominio/` (Python puro) y **configurables**, nunca fijas.
- Registros de solo inserción: las correcciones se guardan aparte, con autor y motivo.
- Pruebas con el cambio, incluyendo anomalías: doble envío, valores raros, números en lugar de letras, registros que no corresponden. Sin esperas fijas en las pruebas de navegador.
- Sin secretos ni datos reales: en desarrollo, solo `manage.py sembrar_prueba`.
- Español, sin emojis.

## Antes de unir a `main`

- Integración continua en verde. Si algo falla, se corrige la causa; no se desactiva la revisión ni se debilita la prueba.
- `ESPECIFICACION.md`, la guía y `memoria/Decisiones.md` al día.
- Revisión de otra persona (plantilla del pull request).
