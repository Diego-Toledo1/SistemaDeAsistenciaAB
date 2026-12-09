---
tipo: peticion
id: P-016
estado: hecha
creada: 2026-11-30
actualizada: 2026-12-09
aprobado_jefe: false
---

# P-016: Alta y contraseña de administradores

## Versión vigente

- **Alcance:** solo administradores. Los empleados no tienen contraseña.
- **Creación:** desde el servidor, sin pantalla por ahora (D-041).
- **Contraseña temporal:** distinta por persona, generada por el sistema, de un solo uso, vence a las 24 h y se muestra una sola vez.
- **Primer acceso:** contraseña temporal, contraseña propia (obligatoria), configuración de la app del segundo factor, entrega de códigos de respaldo.
- **Contraseña propia:** mínimo 10 caracteres, configurable; se rechazan las comunes, las numéricas y las parecidas al usuario.
- **Accesos siguientes:** usuario, contraseña y código de la app.
- Cada alta y cada cambio queda en la bitácora, sin la contraseña.

## Motivo de seguridad

Una contraseña predeterminada común permitiría a cualquiera que la conozca tomar una cuenta nueva antes que su dueño, porque el segundo factor todavía no está configurado.

## Historial

- **2026-11-30** Petición original: contraseña fácil por defecto, cambio obligatorio al iniciar sesión con mínimo de 8 caracteres y después el código. Se expuso el riesgo y el usuario aceptó la recomendación (D-041).
- **2026-11-30** Implementada: `asistencia.seguridad.cuentas`, comandos `crear_administrador` y `restablecer_contrasena`, página de contraseña propia. La temporal se gasta al entrar; si no se termina el cambio, se emite otra. Permisos por grupo, sin superusuario.
- **2026-11-30** Revisión independiente: se corrigió una carrera en la que una sesión anterior podía anular un restablecimiento (severidad media), y seis hallazgos de severidad baja. Con pruebas y mutaciones.
- **2026-11-30** Segunda revisión independiente, con otro revisor: sin impedimentos para el commit. Se corrigieron cinco hallazgos de severidad baja y uno propio (alta de app o respaldos en curso durante un restablecimiento). Se agregó un límite de 5 intentos en 15 min a la contraseña actual al cambiarla, y el procedimiento de incidente en `README.md`.

Relacionadas: [[P-015 Fase 2 celular del puesto]]
- **2026-12-09** En el panel: sección "Administradores" para ver las cuentas y desactivarlas con el código de la app de quien lo hace (D-107, D-132). Nuevo comando `reactivar_administrador` (con motivo y contraseña temporal nueva).
