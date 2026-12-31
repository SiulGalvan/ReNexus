# Renexus 1.0.2 — Custom package builder for HeadRush devices
*Install firmware 5.2 on your legacy HeadRush devices.*

<p align="center"><img src="assets/LockScreenLogo.png" alt="Project Renexus" width="740"></p>

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-orange.svg)](LICENSE)
[![Models ready: MX5](https://img.shields.io/badge/MODELS%20READY-MX5-green)](#)
[![Models beta: Pedalboard and Gigboard](https://img.shields.io/badge/MODELS%20ON%20BETA-Pedalboard%20%26%20Gigboard-red)](#)
[![Release: v1.0.3](https://img.shields.io/badge/Version-1.0.3%20DocMAC%20Update-blue)](#)

**English** | [Português](README.pt-BR.md) | [Español](README.es.md)

**Renexus 1.0.2** builds a custom update package for **legacy HeadRush devices** using the **Flex Prime 5.2.0** rootfs, the **MX5 2.7** container and **NexusCore** (version pinned by `nexuscore.lock`).

> **[☕ Donations](https://buymeacoffee.com/johnstarcz).** ReNexus will remain an open project, continually improved with new features through its module system. If you would like to help expand it, consider donating to support ongoing development.

> **Warning.** Unofficial firmware, not affiliated with HeadRush/inMusic. Flashing modified firmware is at your own risk and may void your warranty. To return to stock, flash a 2.7 updater generated with HR Recovery.

---

### How to download the project (Releases)

To install the mod, download ReNexus Menu and use it to generate the update package.

| File | Description | Direct download |
|---|---|---|
| **ReNexus Menu** | Windows version | Not specified |
| **ReNexus Menu** | macOS version | Not specified |
| **HR Rescue** | Recovery tool for restoring factory state after a failure or returning to 2.7 after installing ReNexus | [Download](https://github.com/SiulGalvan/Headrush-Forge-Patcher/releases/download/v1.0/MX_FORGE_PATCHER_V1.exe) |

## Installation

1. Download ReNexus Menu for Windows or Mac.
2. Run ReNexus Menu and select **Generate Package**.
3. Wait for the update package to be built, normally 4–5 minutes depending on the computer.
4. Select **Open Output Folder**.
5. Run `FirmwareUpdater` (it should show a background bearing the project name).
6. Connect the HeadRush device in firmware update mode.
7. Install the update.
8. Done! The first boot may take up to 3 minutes while new system files are created.

Output includes `FirmwareUpdater/` with `Update.img`, `Config.json` and `Background.png`, plus `construccion.json` (operations and hashes).

## Disclaimer

By using this modification, you accept full responsibility. The developer is not responsible for potential damage, including permanent damage, resulting from installation or use.

## Repository structure

| Path | Purpose |
|---|---|
| `renexus/` | CLI: `python -m renexus` |
| `renexus_menu/`, `run_renexus_menu.py`, `build_menu_exe.bat` | GUI and EXE builder |
| `modules/` | Image modification modules |
| `assets/` | `Config.json`, `Background.png` |
| `docs/` | Status, modules and return-to-2.7 guides |
| `tools/` | HR Rescue, NCM diagnostics and backup tools |
| `nexuscore.lock` | Required NexusCore version/API |

## Features / Modules for everyday use

### NexusDIAG: diagnostic tool

Hardware diagnostics and monitoring for device operating status:

- CPU core usage.
- Free, used and cached RAM.
- Operating temperature.
- Thermal throttling detection.
- Memory overflow detection.

### NexusNET: USB networking

Provides network connectivity through a computer over USB without built-in Wi-Fi.

### Compatibility modes

| Protocol | Intended compatibility |
|---|---|
| **RNDIS** | Windows 10 and earlier |
| **ECM** | macOS and Android (Android not yet tested) |
| **NCM** | Windows 11 |
| **Automode** | Automatic protocol detection |

**Automode** cycles through RNDIS, ECM and NCM until a ping succeeds. This slows connection initialization and is recommended mainly for use across operating systems.

**Manual selection:** edit `mx5net.mode` in the device's root directory.

### Connectivity modes

**Offline:** Local PC-to-pedalboard connection without Internet, using IP `192.168.7.2`. Enables web editor access.

**Online:** Shares the computer's Internet through Windows Internet Connection Sharing (ICS), using IP `192.168.137.2`. ICS must be enabled on the host. Supports Dropbox, Tidal, drum kit package activation, HR Cloud and TONE3K, through the web editor or directly on the pedalboard while connected to an Internet-enabled computer.

### `evil-gates`

Binary patches to `/usr/Evil/Evil`, checked against the original SHA256 and offsets in `patches.json`: `isConnected` and `isWindows`.

### `dns-no-dnssec`

Replaces `/etc/systemd/resolved.conf` with `DNSSEC=no` and `DNSOverTLS=no` to address certain DNS failures, such as when sharing Internet from Windows.

## Advanced modules for development

### `ssh-key`

Adds an OpenSSH public key to `/root/.ssh/authorized_keys` via `ssh_pubkey`. Performs basic format checks and rejects private keys. Never share your private key.

### `timesync` (beta)

Helps `systemd-timesyncd` obtain the correct time once a network route is available (fallback NTP servers and automatic retries). After time is validated, stops the time service for the rest of the session. It does not set the clock at boot or save the time. Useful when HR Cloud sign-in hangs because the clock is incorrect. Details: `docs/README_timesync.md`.

## HR Rescue

Independent GUI/CLI tool for building and validating a rescue `Update.img` from official 2.7 firmware or a user-provided image.

- **Volver v3 (`--wipe`)** wipes the data partition at first boot (presets, database, `usb.img`, 5.x remnants). Can restore a supplied `evil.db` and preserves the factory database if restoration fails. **Wiping is irreversible.**
- **USB diagnostic networking:** RNDIS (Windows 10), NCM (Windows 11), ECM (macOS), device `192.168.7.1/24`, passwordless root console on port `2323`, USB only. In active rescue mode, Evil remaining on the logo is expected while diagnosing without a boot loop.
- **Validation:** checks FIT structure, hashes, ext4, scripts and essential files; produces `VALIDACION.txt`.
- **Console:** suggested or interactive commands and reboot to update mode.

## Troubleshooting

| Issue / question | Check / answer |
|---|---|
| FirmwareUpdater stops at 70% | Associated with a verification loop. Close FirmwareUpdater using Task Manager without disconnecting the pedalboard, then restart the program's installation process. |
| Can I load my 2.7 rigs? | No. Version 2.7 data uses a different format from 5.2. It may be readable but causes multiple system errors. |
| First boot takes a long time | Normal: the device must create the new firmware's data. |
| Slow startup or shutdown | Associated with NexusDIAG saving a long log of the previous session. Install ReNexus without the DIAG module to avoid it. |
| Can I install on Gigboard or Pedalboard? | Only MX5 is currently available. Gigboard and Pedalboard remain under testing and development. |
| Problems with ICS | Every computer has different settings, so ICS cannot be guaranteed everywhere. Contact the project for help diagnosing web access problems. |

## Issue reporting

Some OS-related issues found during testing have been reported and resolved. For NexusNET issues, see `docs/Common Fixes.md`.

## Credits

Thanks to everyone who tested the MX5 for a month and a half and helped verify the stability and operation of the core and its modules.

Thanks also to projects that inspired this work:

- **Tertimun**, for kernels and documentation that helped start porting to Gigboard and Pedalboard: [linux-kernel-rk3288](https://github.com/tertiumndatur/linux-kernel-rk3288).
- **TicT4x**, for Bridge, which enabled collection of MX5 hardware information before development began: [MX-Edit](https://github.com/TicT4x/MX-Edit).
