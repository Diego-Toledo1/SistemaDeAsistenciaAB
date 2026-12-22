# Seguridad

Sistema privado de A&B Servicios de Seguridad Privada y Limpieza: solo se accede por VPN y guarda datos personales y registros laborales.

## Avisar de un problema

- **No abras un issue público** ni lo comentes en un chat de grupo.
- Avisa directamente al responsable técnico del proyecto y a la dirección de la empresa.
- Incluye qué viste, cómo reproducirlo y desde cuándo. No incluyas datos reales de empleados ni contraseñas.

## Qué hacer ante un incidente

- Contraseña temporal usada por otra persona, administrador sin acceso: `README.md`, secciones "Incidente" y "Recuperar el acceso de un administrador".
- Celular perdido o robado: revocarlo en Panel > Celulares y revocar su llave en la VPN.
- Secreto filtrado (llave, contraseña, credencial): cambiarlo de inmediato; borrarlo de git no basta. `docs/DEVSECOPS.md`, sección 4.

## Controles y riesgos conocidos

`docs/DEVSECOPS.md`, sección 5. El sistema no se ha sometido todavía a una revisión de seguridad contra un servidor de prueba: no lo consideres "seguro" hasta hacerla.
