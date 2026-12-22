# Renexus Menu (builder .exe)

Archivos para generar un ejecutable Windows (`Renexus_Menu.exe`) que abre un menu grafico para construir el paquete `FirmwareUpdater/` de Renexus (similar en estilo a HR Rescue).

## Que hace
- Pide los archivos fuente: Flex Prime 5.2.0, MX5 2.7 y `sqlite3` ARM estatico (mod diag).
- Puede **descargar automaticamente** los firmwares oficiales desde inMusic (enlaces configurados en la GUI).
- Puede usar un `sqlite3` ARM integrado (si se empaqueta como `assets/sqlite3`) o uno seleccionado manualmente.
- Permite elegir modulos (todos marcados por defecto).
- Opcional: agrega clave SSH publica (`.pub`) para el modulo `ssh-key`.
- Llama a `nexuscore.build.build(...)` y genera la carpeta `FirmwareUpdater/` con `Update.img`, `Config.json`, `Background.png` y (si el MX5 se aporto como updater .exe/.zip Win) `FirmwareUpdater.exe` + `libusb-1.0.dll`.

## Enlaces oficiales usados por la GUI
- Flex Prime 5.2.0 (Win): `https://cdn.inmusicbrands.com/Software/SGEE/52/HeadRush%20Flex%20Prime%205.2.0%20Firmware%20Updater%20-%20Win.exe.zip`
- MX5 2.7 (Win): `https://cdn.inmusicbrands.com/HeadRush/FW/Aug24_Firmware_Updates/MX5%20v2.7/Windows%20Updater/HeadRush%20MX5%202.7%20Firmware%20Updater%20-%20Win.exe.zip`

## Importante
- No incluye firmware ni binarios propietarios.
- Requiere NexusCore (API compatible segun `nexuscore.lock`).
- La construccion puede tardar varios minutos y consumir ~1 GB RAM (compresion xz).
- `tkinter` no se instala por `pip` en Python estandar de Windows: debe estar incluido en la instalacion de Python (opcion "tcl/tk and IDLE").

## Como compilar el .exe
1. Copia estos archivos a la **raiz del repo renexus** (junto a `renexus/`, `modules/`, `assets/`, `nexuscore.lock`):
   - `run_renexus_menu.py`
   - `renexus_menu/` (carpeta)
   - `build_menu_exe.bat`
2. (Opcional pero recomendado) Coloca el `sqlite3` ARM esperado por `diag` en `assets/sqlite3` para que el exe lo integre.
3. Asegurate de tener NexusCore como carpeta hermana `../nexuscore` (o instalado en Python).
4. Ejecuta `build_menu_exe.bat` en Windows (Python 3.10+ con tkinter; probado con 3.12).
5. Resultado: `dist\Renexus_Menu.exe`

## Si el .bat se cierra al abrir
El `.bat` ahora hace `pause` en errores y al final. Causas comunes:
- Python no esta en PATH.
- Python instalado sin `tcl/tk and IDLE` (tkinter faltante).
- Ejecutaste el `.bat` fuera de la raiz del repo renexus.
- Falta NexusCore o faltan dependencias.

## Ejecucion sin compilar (dev)
Desde la raiz del repo renexus (con NexusCore visible):

```bat
py -3.12 run_renexus_menu.py
```
