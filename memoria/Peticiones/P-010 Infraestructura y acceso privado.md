---
tipo: peticion
id: P-010
estado: definida
creada: 2026-11-26
actualizada: 2026-11-27
aprobado_jefe: false
---

# P-010: Infraestructura y acceso privado

## Versión vigente

- El sistema se aloja en un **VPS de Vultr** (lo contrata la empresa). Propuesta: 4 vCPU, 8 GB RAM, 80–160 GB SSD, Ubuntu Server 24.04 LTS, Docker Compose, Coolify.
- **Solo los dispositivos de A&B** pueden llegar al sistema, por **VPN WireGuard** (administrada con wg-easy, un QR por dispositivo, "VPN siempre activa" en los celulares).
- Desde internet solo queda abierto el puerto de WireGuard; el sistema, Coolify, wg-easy y SSH solo escuchan dentro de la VPN.
- El **servidor WireGuard corre en el VPS**, junto al sistema, Coolify y wg-easy.
  - Motivos: no agrega un punto de falla (el sistema ya depende del VPS); camino directo celular → VPS sin pasar por la oficina; IP pública fija; un solo puerto abierto; todo se administra en un lugar.
- El **Dell PowerEdge** de la oficina se conecta a la VPN **como un dispositivo más**: descarga los respaldos nocturnos y da acceso desde la oficina. Las computadoras de la oficina usan su propia llave (más adelante, opcional: el Dell como puerta de entrada de toda la red de la oficina).

## Historial

- **2026-11-26** Petición original: alojar en el servidor Dell de torre de la empresa ("VPN").
- **2026-11-26** Claude propone el Dell + Cloudflare Tunnel.
- **2026-11-27** Cambio: el usuario no quiere exposición a internet; solo empleados de A&B. Claude propone VPN (WireGuard / Tailscale / Cloudflare + certificado).
- **2026-11-27** Cambio: el sistema va en un VPS en la nube; el usuario considera Coolify o algo de pago.
- **2026-11-27** Cambio: proveedor **Vultr** + WireGuard, con el Dell para acceso desde la oficina. El usuario contrata, Claude monta todo.
- **2026-11-27** Cambio: antes no se sabía dónde corría el servidor WireGuard (el usuario mencionó el Dell), ahora **en el VPS**, con el Dell como dispositivo más (motivo: recomendación de Claude aceptada por el usuario).
