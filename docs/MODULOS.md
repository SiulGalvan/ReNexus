# Módulos

Nota: el módulo `nexusnet` se llamaba `mx5net` hasta 0.1.0. Los archivos que instala dentro de la MX5 conservan sus nombres originales (`mx5net-*`, `mx5net.mode`), igual que los de `diag` (`mx5-*`).

Cada módulo es una carpeta en `modules/<id>/` con `module.json` (id, versión, API, orden, qué toca) y `module.py` (`apply(ctx)`).
Resumen de lo que toca cada módulo:

- **nexusnet** (orden 20): `/usr/Evil/Scripts/mx5net-usb.sh`, `mx5net-dhcp.script`, `mx5net.service` (+ enlace en `multi-user.target.wants`), `90-mx5-usbnet.conf`;
  inserciones con ancla exacta en `usb-otg-audio-start.sh`, `usb-otg-audio-stop.sh`, `setup-mass-storage.sh` y `remove-mass-storage.sh`.
- **diag** (30): `mx5-diag*`, `mx5-backup-evildb` y sus servicios; `/usr/bin/sqlite3` (sha1 `de835699…`, lo aportas tú).
- **evil-gates** (50): 8 zonas de `/usr/Evil/Evil` (C++ `isConnected` en 0x1478968, QML de red/Windows/DEV, 3 bytes de invalidación QV4). Se comprueba el sha256 de los bytes originales.
- **dns-no-dnssec** (60): `/etc/systemd/resolved.conf`.
- **ssh-key** (70): `/root/.ssh/authorized_keys` (añade tu clave pública si la das).

## Añadir un módulo
Copia una carpeta existente, declara en `toca` todo lo que escribes y ejecuta `python -m renexus check`. Si dos módulos tocan lo mismo, la construcción se niega.
