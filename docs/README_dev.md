# dev (beta) — the developer (DEV) menu

Version 0.1.0 · build order 51 · beta

## Quick guide

**What it does.** Evil, the pedal's main program, has a hidden developer page in its Global Settings. This optional module makes that page available (the DEV tab appears in the settings).

**Who it is for.** Developers and testers. If you only want the normal pedal, leave it off: it is not needed for any regular feature.

**What you need to do.**
- In **Renexus Menu**, open the **Development modules** box and tick `dev`. The menu asks for a password; without it the module stays off.
- From the command line, `dev` is left out of builds unless you pass `--beta`.

**Good to know.**
- It changes a few bytes in one file, `/usr/Evil/Evil`. Presets and data are not touched.
- Together with `evil-gates` it applies exactly the same changes that `evil-gates` 0.8.1 applied alone, so you can switch the DEV menu on or off without affecting the network and Windows fixes.
- The build checks that every patched spot holds exactly the expected original bytes; with a different Evil version it stops with a clear message.

## How it works

`patches.json` lists three patches, each with the file offset (`desde`), length, SHA-256 of the original bytes and replacement bytes. The module applies them with the engine's `patch_bytes` to `/usr/Evil/Evil` only if the current bytes match the recorded SHA-256.

| Offset | Length | Kind | What it changes |
|---|---|---|---|
| `0x2253a9c` | 63 | QML text | The expression behind `canAccessDevPage` in the Global Settings page (a check of `/Engine/RedirCtrl/EnableDevAccess`) is replaced by `true`, padded with spaces to the same length. |
| `0x25ab763` | 1 | QV4 unit | The `c` of the `qv4cdata` header of the precompiled Global Settings unit becomes `x`, so Qt rejects that unit. |
| `0x29eddd6` | 1 | QV4 unit | The first letter of the resource name `/Pages/GlobalSettings.qml` becomes `X`, so the precompiled copy is not looked up under that name. |

Qt prefers a precompiled unit over the QML source text. Without the two single-byte changes, the patched expression would never be read. With them, Qt compiles the patched source text at run time.

### Safety properties

- **Same length everywhere**: the size of the file and every other offset stay as they are.
- **Exact match required**: the build refuses to patch bytes that differ from the recorded originals.
- **Declared ranges**: `module.json` lists the three byte ranges, and the NexusCore claim system stops the build if another module touches an overlapping range of `/usr/Evil/Evil`.
- **No third-party content**: only hashes and replacement bytes are stored in the repository.
