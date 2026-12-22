# Changelog

## 0.3.0
- Guía completa de la vuelta a 2.7 (`docs/VOLVER_A_2.7.md`) con estado de pruebas por paso.
- Herramientas en `tools/`: HR Rescue 0.2.0, RespaldoEvil 1.0.1 (fuentes), diagnóstico NCM, y el armador antiguo marcado como obsoleto.
- `THIRD_PARTY_LICENSES.md` actualizado (código MIT de TicT4x ahora incluido en `tools/`).

## 0.2.0
- La salida es ahora la carpeta `FirmwareUpdater/` con el actualizador oficial de la MX5 del usuario (exe y dll), el `Update.img` nuevo y el `Config.json` y `Background.png` de `assets/`.
- Requiere NexusCore 0.2.x. Se elimina la referencia al contrato; se añade `THIRD_PARTY_LICENSES.md`.

## 0.1.1
- El módulo `mx5net` pasa a llamarse `nexusnet` (id y carpeta). El contenido es el mismo: los nombres que quedan dentro del equipo (`mx5net-usb.sh`, `mx5net.service`, `mx5net.mode`, `mx5-diag*`…) no cambian, así que la imagen resultante es idéntica en contenido a la de 0.1.0.

## 0.1.0 — línea base (MX5 B 0.8.1)
- Primer estado publicable: 5 módulos que reproducen el MX5 B 0.8.1 sobre NexusCore 0.1.x.
- Lanzador `python -m renexus build|check`, `nexuscore.lock`, pruebas y CI.
- Documentado el riesgo conocido de volver a 2.7 (sin mitigación en esta versión).
