---
tipo: peticion
id: P-016
estado: definida
creada: 2026-11-30
actualizada: 2026-11-30
aprobado_jefe: false
---

# P-016: Alta y contraseña de administradores

## Versión vigente

- **Alcance:** solo administradores. Los empleados no tienen contraseña.
- **Creación:** desde el servidor, sin pantalla por ahora (D-041).
- **Contraseña temporal:** distinta por persona, generada por el sistema, de un solo uso, vence a las 24 h y se muestra una sola vez.
- **Primer acceso:** contraseña temporal, contraseña propia (obligatoria), configuración de la app del segundo factor, entrega de códigos de respaldo.
- **Contraseña propia:** mínimo 10 caracteres, configurable (hoy el sistema exige 12); se rechazan las comunes, las numéricas y las parecidas al usuario.
- **Accesos siguientes:** usuario, contraseña y código de la app.
- Cada alta y cada cambio queda en la bitácora, sin la contraseña.

## Motivo de seguridad

Una contraseña predeterminada común permitiría a cualquiera que la conozca tomar una cuenta nueva antes que su dueño, porque el segundo factor todavía no está configurado.

## Historial

- **2026-11-30** Petición original: contraseña fácil por defecto, cambio obligatorio al iniciar sesión con mínimo de 8 caracteres y después el código. Se expuso el riesgo y el usuario aceptó la recomendación (D-041).

Relacionadas: [[P-015 Fase 2 celular del puesto]]
