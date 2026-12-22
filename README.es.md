<p align="center">
  <img src="assets/LockScreenLogo.png" alt="Project Renexus" width="740">
</p>

# Renexus 0.3.0 — Herramientas para construir firmware personalizado para HeadRush MX5

[English](README.md) | [Português](README.pt-BR.md) | **Español**

**Renexus 0.3.0** construye un paquete de actualización personalizado para **HeadRush MX5 (HG04)** utilizando el rootfs de **Flex Prime 5.2.0 (HG12)**, el contenedor de **MX5 2.7** y **NexusCore** (versión fijada por `nexuscore.lock`). Esta versión reproduce mediante módulos la línea base **MX5 B 0.8.1**.

> **Advertencia:** Proyecto no oficial. Modificar firmware puede dejar el equipo inservible. Lee `docs/ESTADO.md` y `docs/VOLVER_A_2.7.md`, haz copias de seguridad y comprueba las opciones de recuperación de tu modelo antes de instalar. No se distribuye firmware propietario.

## Qué genera

El resultado incluye `FirmwareUpdater/` con `Update.img`, `Config.json` y `Background.png`, además de `construccion.json` (operaciones y hashes). Si el archivo de MX5 procede del actualizador Windows `.exe`/`.zip`, puede incluir `FirmwareUpdater.exe` y `libusb-1.0.dll`; con un `Update.img` suelto pueden faltar.

```text
FirmwareUpdater/
  FirmwareUpdater.exe    (when supplied by the official Windows MX5 updater)
  libusb-1.0.dll         (when supplied by the official Windows MX5 updater)
  Update.img
  Config.json
  Background.png
construccion.json
```

## Archivos necesarios

- Actualizador o imagen de **Flex Prime 5.2.0**.
- Actualizador o imagen de **MX5 2.7** (preferible `.exe`/`.zip` de Windows).
- Binario **sqlite3 ARM estático** para el módulo `diag` (aportado por el usuario).

Descarga los actualizadores oficiales o selecciónalos en el menú. La GUI puede descargarlos automáticamente.

- [Flex Prime 5.2.0 (Windows)](https://cdn.inmusicbrands.com/Software/SGEE/52/HeadRush%20Flex%20Prime%205.2.0%20Firmware%20Updater%20-%20Win.exe.zip)
- [MX5 2.7 (Windows)](https://cdn.inmusicbrands.com/HeadRush/FW/Aug24_Firmware_Updates/MX5%20v2.7/Windows%20Updater/HeadRush%20MX5%202.7%20Firmware%20Updater%20-%20Win.exe.zip)

## Contenido del repositorio

| Path | Role |
|---|---|
| `renexus/` | CLI: `python -m renexus` |
| `renexus_menu/`, `run_renexus_menu.py`, `build_menu_exe.bat` | GUI and EXE builder |
| `modules/` | Image modification modules |
| `assets/` | `Config.json`, `Background.png` |
| `docs/` | Status, modules, return to 2.7 |
| `tools/` | HR Rescue, NCM diagnostics, backup utilities |
| `nexuscore.lock` | Required NexusCore version/API |

## Requisitos

- **Windows 10/11** (entorno probado).
- **Python 3.10+**, recomendado 3.12 (probado 3.12/3.13).
- **tkinter** para la GUI.
- NexusCore instalado, en `../nexuscore` o localizado mediante `NEXUSCORE_PATH`.
- La compresión puede tardar varios minutos y consumir alrededor de **1 GB de RAM libre**.

## Opción A: menú gráfico (recomendada)

Abre `Renexus_Menu.exe`. Selecciona los archivos Flex/MX5 (`.zip`, `.exe`, `Update.img`) o deja activada la descarga automática. Elige `sqlite3` ARM integrado si está disponible o selecciónalo manualmente. Ajusta los módulos (todos activados por defecto para reproducir 0.8.1), añade opcionalmente una **clave SSH pública** `.pub`, selecciona la salida, ejecuta **Verificar módulos (check)** y luego **Generar paquete (FirmwareUpdater)**. Con la MX5 en modo actualización, abre `FirmwareUpdater.exe` si está incluido.

El menú extrae los ZIP oficiales y detecta los archivos internos. Si falta `sqlite3` y está seleccionado `diag`, la construcción falla o solicita el archivo. Si se marca `ssh-key` sin proporcionar `.pub`, puede continuar sin el parámetro SSH y mostrar un aviso.

## Opción B: compilar el menú EXE

Desde la raíz de Renexus, instala Python 3.10+ con **tcl/tk and IDLE** y **Add python.exe to PATH**. Se recomienda NexusCore en `../nexuscore` y `sqlite3` ARM en `assets/sqlite3` (preferido) o `tools/sqlite3`. Ejecuta `build_menu_exe.bat`; el resultado es `dist\Renexus_Menu.exe`.

El BAT busca `py -3.12`, `py -3` o `python`; comprueba tkinter, crea `.venv`, instala PyInstaller, incorpora NexusCore y sqlite3 cuando existen y empaqueta la GUI con `--onefile --windowed`. Si falla, deja la ventana abierta; comprueba PATH, tkinter, directorio de ejecución, NexusCore y dependencias.

## Opción C: línea de comandos

```powershell
python -m renexus check
python -m renexus build --flex "RUTA/Flex.zip" --mx5 "RUTA/MX5.zip" --out salida --sqlite3 "RUTA/sqlite3"
python -m renexus build --flex "RUTA/Flex.zip" --mx5 "RUTA/MX5.zip" --out salida --sqlite3 "RUTA/sqlite3" --ssh-pubkey "RUTA/id_ed25519.pub"
```

`--sqlite3` es obligatorio en el CLI actual para `diag`. `--ssh-pubkey` es opcional y debe apuntar exclusivamente a una **clave pública**. La construcción comprueba la compatibilidad con `nexuscore.lock`.

## Módulos incluidos

### `nexusnet`

Red USB: RNDIS/ECM/NCM/auto, IP `192.168.7.1` y `192.168.137.2`, DHCP opcional y registro persistente. Instala `mx5net-usb.sh`, `mx5net-dhcp.script`, `mx5net.service` y `90-mx5-usbnet.conf`; integra scripts USB de Evil (`usb-otg-audio-start.sh`, `usb-otg-audio-stop.sh`, `setup-mass-storage.sh`, `remove-mass-storage.sh`).

### `diag`

Diagnóstico de solo lectura y copia de `evil.db` al arranque. Instala `sqlite3` ARM en `/usr/bin/sqlite3`, comprueba SHA1 `de835699d712c564a69c135e7cbeefa132c5db2d`, añade `mx5-backup-evildb`, `mx5-diag-dump`, `mx5-diag-ext`, `mx5-diag-log` y servicios systemd.

### `evil-gates`

Parches binarios en `/usr/Evil/Evil` con SHA256 del original y offsets definidos en `patches.json`: `isConnected`, `isWindows`, acceso DEV e invalidación de tres unidades QV4. No incluye el binario Evil; la asociación exacta de cada byte QV4 a cada parche QML no está determinada.

### `dns-no-dnssec`

Sustituye `/etc/systemd/resolved.conf` con `DNSSEC=no` y `DNSOverTLS=no` para evitar ciertos problemas de resolución, por ejemplo al compartir Internet desde Windows.

### `ssh-key`

Añade una clave pública OpenSSH a `/root/.ssh/authorized_keys` mediante `ssh_pubkey`. Comprueba el formato y rechaza claves privadas. Nunca compartas tu clave privada.

## HR Rescue

**HR Rescue**, en `tools/hr-rescue`, es una herramienta GUI/CLI independiente para generar y validar un `Update.img` de rescate a partir de firmware oficial 2.7 o de una imagen propia.

- **Volver v3 (`--wipe`)**: limpia la partición de datos al primer arranque (presets, base de datos, `usb.img` y restos 5.x); puede restaurar una `evil.db` proporcionada y conserva la de fábrica si falla. **El borrado es irreversible.**
- **Red USB de diagnóstico**: RNDIS (Windows 10), NCM (Windows 11), ECM (macOS); pedalera `192.168.7.1/24`; consola root por puerto `2323` sin contraseña, únicamente por USB. No hay SSH en 2.7. En rescate, que Evil permanezca en el logo es esperado.
- **Validación**: estructura FIT, hashes, ext4, scripts y archivos esenciales; genera `VALIDACION.txt`.
- **Consola**: comandos sugeridos/interactivos y reinicio a modo actualización.

```powershell
python -m hrrescue
python -m hrrescue build --model pedalboard --wipe --yes --db evil.db --net ncm
python -m hrrescue build --src MiUpdate.img --net rndis
python -m hrrescue validate Update.img
python -m hrrescue console --suggested
python -m hrrescue console --reboot-loader
```

`tools/hr-rescue/build_exe.bat` → `dist/HR_Rescue.exe`.

**Precauciones:** no todas las funciones están probadas en todos los modelos; Gigboard no tiene recuperación con pedales. Antes de abrir la consola, configura en el PC la IP USB fija `192.168.7.2/24`.

## Flujo recomendado

1. Lee `docs/ESTADO.md` y `docs/VOLVER_A_2.7.md`.
2. Prepara NexusCore compatible según `nexuscore.lock`.
3. Obtén los actualizadores oficiales Flex 5.2.0 y MX5 2.7 y el `sqlite3` ARM correcto.
4. Genera el paquete mediante menú o CLI y revisa `construccion.json`.
5. Usa `FirmwareUpdater.exe` con la MX5 en modo actualización.

## Solución de problemas

| Problema | Comprobación |
|---|---|
| NexusCore no encontrado | Usa `../nexuscore` o `NEXUSCORE_PATH`. |
| No cumple `nexuscore.lock` | Instala la versión compatible. |
| Falta tkinter | Reinstala Python con **tcl/tk and IDLE**. |
| Falla `diag` | Verifica el binario ARM y su SHA1. |
| Falta `FirmwareUpdater.exe` | Proporciona el updater MX5 `.exe`/`.zip` de Windows. |
| Construcción lenta o mucha RAM | La compresión xz puede tardar minutos y usar ~1 GB. |

## Estado y limitaciones

**Advertencia:** Proyecto no oficial. Modificar firmware puede dejar el equipo inservible. Lee `docs/ESTADO.md` y `docs/VOLVER_A_2.7.md`, haz copias de seguridad y comprueba las opciones de recuperación de tu modelo antes de instalar. No se distribuye firmware propietario.

## Créditos y licencias

Consulta los archivos de licencia del repositorio y `THIRD_PARTY_LICENSES.md`. HR Rescue utiliza módulos de **HR.FORGE.PATCHER** de TicT4x (MIT), según su README.

## Nota legal y seguridad

**Advertencia:** Proyecto no oficial. Modificar firmware puede dejar el equipo inservible. Lee `docs/ESTADO.md` y `docs/VOLVER_A_2.7.md`, haz copias de seguridad y comprueba las opciones de recuperación de tu modelo antes de instalar. No se distribuye firmware propietario.
