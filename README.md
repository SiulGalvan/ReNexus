<p align="center">
  <img src="assets/LockScreenLogo.png" alt="Project Renexus" width="740">
</p>

# Renexus 0.3.0 — Custom firmware package builder for HeadRush MX5

**English** | [Português](README.pt-BR.md) | [Español](README.es.md)

**Renexus 0.3.0** builds a custom update package for **HeadRush MX5 (HG04)** using the **Flex Prime 5.2.0 (HG12)** rootfs, the **MX5 2.7** container and **NexusCore** (version pinned by `nexuscore.lock`). This release reproduces the **MX5 B 0.8.1** baseline through modules.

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

- [Flex Prime 5.2.0 (Windows)](https://cdn.inmusicbrands.com/Software/SGEE/52/HeadRush%20Flex%20Prime%205.2.0%20Firmware%20Updater%20-%20Win.exe.zip)
- [MX5 2.7 (Windows)](https://cdn.inmusicbrands.com/HeadRush/FW/Aug24_Firmware_Updates/MX5%20v2.7/Windows%20Updater/HeadRush%20MX5%202.7%20Firmware%20Updater%20-%20Win.exe.zip)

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
- **Python 3.10+**, 3.12 recommended (3.12/3.13 tested).
- **tkinter** for the GUI.
- NexusCore installed, at `../nexuscore`, or located through `NEXUSCORE_PATH`.
- Compression can take several minutes and use about **1 GB of free RAM**.

## Option A: graphical menu (recommended)

Open `Renexus_Menu.exe`. Select Flex/MX5 files (`.zip`, `.exe`, `Update.img`) or enable automatic download. Use bundled ARM `sqlite3` if present or choose it manually. Adjust modules (all selected by default to reproduce 0.8.1), optionally provide an **SSH public key** `.pub`, choose an output folder, run **Check modules**, then **Generate package (FirmwareUpdater)**. With the MX5 in update mode, open `FirmwareUpdater.exe` if included.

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

### `nexusnet`

USB networking: RNDIS/ECM/NCM/auto, IPs `192.168.7.1` and `192.168.137.2`, optional DHCP and persistent logging. Installs `mx5net-usb.sh`, `mx5net-dhcp.script`, `mx5net.service`, `90-mx5-usbnet.conf` and hooks Evil USB scripts (`usb-otg-audio-start.sh`, `usb-otg-audio-stop.sh`, `setup-mass-storage.sh`, `remove-mass-storage.sh`).

### `diag`

Read-only diagnostics and `evil.db` backup at boot. Installs ARM `sqlite3` at `/usr/bin/sqlite3`, checks SHA1 `de835699d712c564a69c135e7cbeefa132c5db2d`, adds `mx5-backup-evildb`, `mx5-diag-dump`, `mx5-diag-ext`, `mx5-diag-log` and systemd services.

### `evil-gates`

Binary patches to `/usr/Evil/Evil` checked against original SHA256 and offsets in `patches.json`: `isConnected`, `isWindows`, DEV menu access and invalidation of three QV4 units. Does not contain the Evil binary; the exact mapping of QV4 bytes to QML patches is not established.

### `dns-no-dnssec`

Replaces `/etc/systemd/resolved.conf` with `DNSSEC=no` and `DNSOverTLS=no` to avoid some DNS failures, such as with Windows Internet sharing.

### `ssh-key`

Appends an OpenSSH public key to `/root/.ssh/authorized_keys` using `ssh_pubkey`. Performs basic format validation and rejects private keys. Never share a private key.

## HR Rescue

**HR Rescue**, under `tools/hr-rescue`, is a separate GUI/CLI tool for generating and validating a rescue `Update.img` from official 2.7 firmware or a user-provided image.

- **Volver v3 (`--wipe`)**: wipes the data partition on first boot (presets, database, `usb.img`, 5.x leftovers); can restore a supplied `evil.db` and keeps the factory DB if restoration fails. **Wiping is irreversible.**
- **USB diagnostic network**: RNDIS (Windows 10), NCM (Windows 11), ECM (macOS); device `192.168.7.1/24`; passwordless root console on port `2323`, USB only. There is no SSH in 2.7. During rescue, Evil remaining on the logo is expected.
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

## Credits and licenses

See repository license files and `THIRD_PARTY_LICENSES.md`. HR Rescue uses modules from TicT4x’s **HR.FORGE.PATCHER** (MIT), according to its README.

## Legal and safety notice

**Warning:** Unofficial project. Modified firmware can render the device unusable. Read `docs/ESTADO.md` and `docs/VOLVER_A_2.7.md`, back up your data and understand your model’s recovery options before flashing. No proprietary firmware is distributed.
