# factory-reset — wipe the pedal's data on the first boot after installing

Version 0.1.0 · build order 10

## Quick guide

**What it does.** Installing a new Renexus package over data left by another firmware can leave the pedal in a bad state (boot loops on the logo, missing presets, a full data partition). The safe way to install is with a factory reset. This module does that for you: the **first time the pedal boots after the package is installed**, it erases everything stored on the pedal's data partition, and the pedal then starts as if it were new.

**What is erased.** Presets and rigs, the database, the contents of the pedal's USB disk (drum kits, impulse responses, your files), saved settings (including the USB network mode file `mx5net.mode`, so the default mode applies again) and any leftovers of older firmware.

**What is not erased.** The firmware itself and everything Renexus installs in it (the modules you selected, your SSH public key).

**What you need to do.**
- **Back up first.** Use RespaldoEvil, or copy your files in disk mode, before installing.
- Leave the **Factory reset** option ticked in Renexus Menu (it is ticked by default). The menu shows a warning when you build a package that includes it.
- Install the package and let the pedal boot; the first start takes a bit longer.
- If you do **not** want the reset (for example you are only reinstalling and want to keep your presets), untick the **Factory reset** option before building.

**Good to know.**
- The reset runs **once per package**. Every package you build has its own ID, so installing the same file again does not wipe a second time. Build a new package if you want another reset.
- It cannot be undone.

## How it works

The module installs three things in the firmware: the script `/usr/sbin/renexus-reset`, the systemd unit `/etc/systemd/system/renexus-reset.service` and its link in `local-fs.target.wants`. At build time a random ID is written into the script.

The unit runs very early in the boot: after `data.mount` and **before** `overlayfs-setup.service`, `etc.mount` and `var.mount`. That is the moment when nothing is using the data partition yet and the `/etc` and `/var` overlays (stored in `/data/system`) have not been mounted, so they are also cleared and created again from scratch.

The script, step by step:

1. Does nothing if the ID was not replaced, if `/data` does not exist, or if `/data` is not a mounted partition (it never works on the empty mount-point directory).
2. Reads `/data/renexus-reset.mark`. If it already holds this package's ID, it stops: the reset has been done.
3. Deletes every file, hidden file and symbolic link in `/data` with `rm -rf` (it deletes for real instead of moving, so it also works when the partition is full). It keeps `lost+found` and the `renexus-reset.*` marks.
4. If nothing was left behind, it writes the package ID to the mark file. Otherwise it logs the failures and tries again at the next boot. It never blocks the boot.
5. Calls `sync`.

After that the pedal's normal start-up script finds an empty data partition and does its first-start work: factory database, impulse responses, logo and a new USB disk.

Messages are written to the system journal under the name `renexus-reset`.

### Safety properties

- **Declared files**: `module.json` lists the three files it creates; the NexusCore claim system stops the build if another module touches the same paths.
- **Once per package**: the mark file stores the package ID.
- **Only on the real data partition**: the script checks that `/data` is a mount point.
- **Never blocks the boot**: the script always exits successfully.
