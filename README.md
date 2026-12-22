<p align="center">
  <img src="assets/LockScreenLogo.png" alt="Project Renexus" width="740">
</p>

# Renexus 1.0.0 — Custom package builder for HeadRush legacy

**English** | [Português](README.pt-BR.md) | [Español](README.es.md)

**Renexus 1.0.0** builds a custom update package for **HeadRush legacy** using the **Flex Prime 5.2.0** rootfs, the **MX5 2.7** container and **NexusCore** (version pinned by `nexuscore.lock`).

> **Warning:** Unofficial project. Modified firmware can render the device unusable. Read `docs/ESTADO.md` and `docs/VOLVER_A_2.7.md`, back up your data and understand your model’s recovery options before flashing. No proprietary firmware is distributed.

## Generated output

Output includes `FirmwareUpdater/` containing `Update.img`, `Config.json` and `Background.png`, plus `construccion.json` (operations and hashes). If MX5 input is a Windows `.exe`/`.zip` updater, it may also include `FirmwareUpdater.exe` and `libusb-1.0.dll`; those files may be absent when only a standalone `Update.img` is supplied.

```text
FirmwareUpdater/
  FirmwareUpdater.exe    (when supplied by the official Windows MX5 updater)
  libusb-1.0.dll         (when supplied by the official Windows MX5 updater)
  Update.img
  Config.json
  Background.png
construccion.json
```

## Required downloads

- **Flex Prime 5.2.0** updater or image.
- **MX5 2.7** updater or image (Windows `.exe`/`.zip` preferred).
- User-supplied **static ARM sqlite3** binary for the `diag` module.

Get the official updaters or select them in the menu. The GUI can download them automatically.

## Repository layout

| Path | Role |
|---|---|
| `renexus/` | CLI: `python -m renexus` |
| `renexus_menu/`, `run_renexus_menu.py`, `build_menu_exe.bat` | GUI and EXE builder |
| `modules/` | Image modification modules |
| `assets/` | `Config.json`, `Background.png` |
| `docs/` | Status, modules, return to 2.7 |
| `tools/` | HR Rescue, NCM diagnostics, backup utilities |
| `nexuscore.lock` | Required NexusCore version/API |

## Requirements

- **Windows 10/11** (tested environment).
- **Python 3.10+**
- **tkinter** for the GUI.
- NexusCore installed, at `../nexuscore`, or located through `NEXUSCORE_PATH`.
- Compression can take several minutes and use about **1 GB of free RAM**.

## Option A: graphical menu (recommended)

Open `Renexus_Menu.exe`. Select Flex/MX5 files (`.zip`, `.exe`, `Update.img`) or enable automatic download. Use bundled ARM `sqlite3`. Adjust modules (all selected by default), optionally, for dev, provide an **SSH public key** `.pub`, choose an output folder, run **Check modules**, then **Generate package (FirmwareUpdater)**.

The menu extracts official ZIP files and detects their contents. If `sqlite3` is missing while `diag` is selected, the build fails or asks for the file. Selecting `ssh-key` without a `.pub` may continue without the SSH argument and display a warning.

## Option B: build the menu EXE

From the Renexus repository root, install Python 3.10+ with **tcl/tk and IDLE** and **Add python.exe to PATH**. NexusCore at `../nexuscore` and ARM `sqlite3` at `assets/sqlite3` (preferred) or `tools/sqlite3` are recommended. Run `build_menu_exe.bat`; output is `dist\Renexus_Menu.exe`.

The BAT looks for `py -3.12`, `py -3` or `python`; checks tkinter, creates `.venv`, installs PyInstaller, includes NexusCore and sqlite3 when present, and bundles the GUI using `--onefile --windowed`. If it fails, the window stays open; check PATH, tkinter, working directory, NexusCore and dependencies.

## Option C: command line

```powershell
python -m renexus check
python -m renexus build --flex "RUTA/Flex.zip" --mx5 "RUTA/MX5.zip" --out salida --sqlite3 "RUTA/sqlite3"
python -m renexus build --flex "RUTA/Flex.zip" --mx5 "RUTA/MX5.zip" --out salida --sqlite3 "RUTA/sqlite3" --ssh-pubkey "RUTA/id_ed25519.pub"
```

`--sqlite3` is required by the current CLI for `diag`. `--ssh-pubkey` is optional and must reference a **public key only**. The build checks compatibility with `nexuscore.lock`.

## Included modules

# NexusDIAG – Diagnostic Tool

A hardware diagnostic and monitoring utility designed to provide detailed information about the device's operating status.

**Monitored parameters:**

* CPU core utilization.
* RAM status: free, used, and cached memory.
* Operating temperature.
* Thermal throttling detection.
* Memory overflow detection.

# NexusNET – USB Network Host

Implementation of a USB network host that emulates a network connection through a computer, providing network connectivity to the pedalboard without requiring a built-in Wi-Fi interface.

# Compatibility Modes

NexusNET supports multiple connection protocols to ensure compatibility with different operating systems:

|Protocol|Intended Compatibility|
|:-|:-|
|**RNDIS**|Windows 10 and earlier versions|
|**ECM**|macOS and Android (Android support pending testing)|
|**NCM**|Windows 11|
|**Automode**|Automatic protocol detection|

**Automode:** Automatically cycles through RNDIS, ECM, and NCM until a successful ping response is received. This process increases connection initialization time, so it is recommended only when using the device across multiple operating systems.

**Manual Selection:** Users can also manually specify the connection protocol by editing the `nexusnet.mode` configuration file, located in the device's root directory.

# Connectivity Modes

NexusNET supports two operating modes:

**A. Offline Mode**

Establishes a local connection between the computer and the pedalboard without requiring Internet access, use the IP: 192.168.7.2

* Enables access to the web editor.

**B. Online Mode**

Allows the pedalboard to share the computer's Internet connection through Windows Internet Connection Sharing (ICS). Use the IP 192.168.137.2

* Requires Internet Connection Sharing to be enabled on the host computer.
* Provides access to online services and Internet-dependent features.

Available features in this mode include:

* Dropbox integration.
* Tidal access.
* Drum kit package activation.
* HR Cloud access.
* TONE3K access.

These features can be accessed both through the web editor and directly from the pedalboard, provided the device remains connected to a computer with Internet access.
### `evil-gates`

Binary patches to `/usr/Evil/Evil` checked against original SHA256 and offsets in `patches.json`: `isConnected`, `isWindows`, DEV menu access and invalidation of three QV4 units. Does not contain the Evil binary; the exact mapping of QV4 bytes to QML patches is not established.

### `dns-no-dnssec`

Replaces `/etc/systemd/resolved.conf` with `DNSSEC=no` and `DNSOverTLS=no` to avoid some DNS failures, such as with Windows Internet sharing.

### `ssh-key`

Appends an OpenSSH public key to `/root/.ssh/authorized_keys` using `ssh_pubkey`. Performs basic format validation and rejects private keys. Never share a private key.

## HR Rescue

**HR Rescue**, under `tools/hr-rescue`, is a separate GUI/CLI tool for generating and validating a rescue `Update.img` from official 2.7 firmware or a user-provided image.

- **Volver v3 (`--wipe`)**: wipes the data partition on first boot (presets, database, `usb.img`, 5.x leftovers); can restore a supplied `evil.db` and keeps the factory DB if restoration fails. **Wiping is irreversible.**
- **USB diagnostic network**: RNDIS (Windows 10), NCM (Windows 11), ECM (macOS); device `192.168.7.1/24`; passwordless root console on port `2323`, USB only. If active rescue mode, Evil engine remaining on the logo as expected for search clues on the device without a bootloop.
- **Validation**: FIT structure, hashes, ext4, scripts and key files; produces `VALIDACION.txt`.
- **Console**: suggested/interactive commands and reboot to update mode.

```powershell
python -m hrrescue
python -m hrrescue build --model pedalboard --wipe --yes --db evil.db --net ncm
python -m hrrescue build --src MiUpdate.img --net rndis
python -m hrrescue validate Update.img
python -m hrrescue console --suggested
python -m hrrescue console --reboot-loader
```

`tools/hr-rescue/build_exe.bat` → `dist/HR_Rescue.exe`.

**Caution:** Not every function has been tested on every model; Gigboard has no footswitch recovery mode. Before using the console, set the PC USB interface to static IP `192.168.7.2/24`.

## Recommended workflow

1. Read `docs/ESTADO.md` and `docs/VOLVER_A_2.7.md`.
2. Prepare a NexusCore version matching `nexuscore.lock`.
3. Obtain official Flex 5.2.0 and MX5 2.7 updaters and the correct ARM `sqlite3`.
4. Build via menu or CLI and inspect `construccion.json`.
5. Use `FirmwareUpdater.exe` with the MX5 in update mode.

## Troubleshooting

| Issue | Check |
|---|---|
| NexusCore not found | Use `../nexuscore` or `NEXUSCORE_PATH`. |
| `nexuscore.lock` mismatch | Install the required version. |
| tkinter missing | Reinstall Python with **tcl/tk and IDLE**. |
| `diag` fails | Check the ARM binary and SHA1. |
| `FirmwareUpdater.exe` missing | Supply the Windows MX5 `.exe`/`.zip` updater. |
| Slow build / high RAM | xz compression can take minutes and use ~1 GB. |

## Status and limitations

**Warning:** Unofficial project. Modified firmware can render the device unusable. Read `docs/ESTADO.md` and `docs/VOLVER_A_2.7.md`, back up your data and understand your model’s recovery options before flashing. No proprietary firmware is distributed.

## Troubleshooting NexusNET
Some general problems during testing caused by the OS have already been reported and successfully fixed, if you have problems related to using nexusnet, check the `docs/Common fixes.md` 

## Legal and safety notice

**Warning:** Unofficial project. Modified firmware can render the device unusable. Read `docs/ESTADO.md` and `docs/VOLVER_A_2.7.md`, back up your data and understand your model’s recovery options before flashing. No proprietary firmware is distributed.

## Credits
Thank you to all the MX5 testers who for a month and a half helped verify the stability and functionality of the core and its modules.
Also, thank you for the work of the following repos that inspired the development of this project:

Tertimun, for providing the kernels and documentation to know how to start porting to Gigboard and Pedalboard:
(https://github.com/tertiumndatur/linux-kernel-rk3288)

TicT4x, for developing bridge, which allowed us to gather all the necessary data about the MX5 hardware before starting development:
(https://github.com/TicT4x/MX-Edit)
