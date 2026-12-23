# ssh-key — your SSH public key on the pedal

Version 0.8.1 · build order 70

## Quick guide

**What it does.** It lets you open a remote command line on the MX5 from your computer (SSH) without typing a password, using your own key.

**What you need.**
- An SSH key pair on your computer. If you do not have one, create it in a terminal with `ssh-keygen -t ed25519`. This produces two files: a private key (keep it secret) and a public key ending in `.pub`.
- The network connection from the `nexusnet` module (the pedal is reachable at `192.168.7.1`).

**Using it.**
1. When you build the firmware, give the path to your **public** key (`.pub` file):
   `python -m renexus build ... --ssh-pubkey C:\path\to\id_ed25519.pub`
2. Install the firmware.
3. Connect with `ssh root@192.168.7.1` (or `root@192.168.137.2` when using Windows connection sharing).

**Important.**
- Only ever give the **public** key. The builder refuses anything that looks like a private key.
- If you leave the option out, the module does nothing and the firmware is built without it.
- Your key is never stored in the repository; it only ends up inside the firmware image you build for yourself. Do not share that image with other people if you do not want them to see your public key.

## How it works

The module reads the `ssh_pubkey` parameter (the text of the `.pub` file). The launcher (`python -m renexus build --ssh-pubkey FILE`) reads the file and rejects it if it contains `PRIVATE KEY`.

Checks in the module:

- An empty parameter means the module returns without doing anything.
- The key must start with `ssh-ed25519 `, `ssh-rsa ` or `ecdsa-sha2-`; otherwise the build stops with an explanation.
- A value containing `PRIVATE KEY` stops the build.

If the firmware already has `/root/.ssh/authorized_keys`, its content is kept (a newline is added if missing) and your key is appended on a new line. If it does not exist, the file is created. The file is written with mode `0644`, owned by root, inside the firmware's root filesystem.

The module declares `/root/.ssh/authorized_keys` as the only path it owns.
