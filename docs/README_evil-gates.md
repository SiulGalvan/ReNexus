# evil-gates — unlocking Evil 5.2 features on the MX5

Version 0.8.1 · build order 50

## Quick guide

**What it does.** The Evil application (the pedal's main program) in the Flex Prime 5.2.0 firmware contains checks that were written for the Flex Prime hardware and for specific computer setups. On the MX5 these checks would block or hide features. This module adjusts them so that on the MX5:

- Evil considers the pedal connected to the network (so online features such as HeadRush Cloud are available),
- the "is Windows" check passes,
- the developer (DEV) menu is accessible.

**What you need to do.** Nothing. The module is applied automatically at install time and has no settings.

**Good to know.**
- It changes only a few bytes of one file, `/usr/Evil/Evil`. Your presets and data are not touched.
- The build checks that every patched spot contains exactly the expected original bytes. If you try to build from a different Evil version, the build stops with a clear message instead of corrupting anything.
- Because the repository contains no firmware, the file holds only offsets, checksums of the original bytes and the replacement bytes.

## How it works

`patches.json` lists eight patches. Each entry has the file offset (`desde`), the length, the SHA-256 of the original bytes and the replacement bytes in hex. The module builds a list of `(offset, ("sha256", original_hash), new_bytes)` and applies it with the engine's `patch_bytes` to `/usr/Evil/Evil`. A patch is applied only if the SHA-256 of the bytes currently at that offset equals the recorded value.

| Offset | Length | Kind | Replacement |
|---|---|---|---|
| `0x1478968` | 8 | ARM code | `01 00 a0 e3  1e ff 2f e1` = `mov r0, #1; bx lr` |
| `0x193e654` | 28 | QML text | `true` padded with spaces |
| `0x193e961` | 28 | QML text | `true` padded with spaces |
| `0x21ff8f8` | 16 | QML text | `true` padded with spaces |
| `0x2253a9c` | 63 | QML text | `true` padded with spaces |
| `0x25ab763` | 1 | QV4 unit | `x` |
| `0x29eddd6` | 1 | QV4 unit | `X` |
| `0x29f0866` | 1 | QV4 unit | `X` |

### 1. Native check (C++)

The function at `0x1478968` (Evil's `isConnected` check) is replaced by a stub that returns 1 immediately. Evil's executable is ARM code, so the two instructions are `mov r0, #1` and `bx lr`; the original eight bytes are overwritten and nothing else changes.

### 2. QML expressions

Evil's user interface is written in QML and the source text is embedded in the executable. Four expressions that control the network state, the Windows check and access to the DEV menu are replaced with the literal `true`. The replacement is padded with spaces to the same length as the original so that no offsets in the file move.

### 3. Precompiled QML units (QV4)

Qt can ship QML as precompiled units. If a precompiled copy of a patched expression were still accepted, it would be used instead of the patched source text and the QML patch would have no effect on that screen. The module therefore changes a single byte in each of three precompiled units (`0x25ab763`, `0x29eddd6`, `0x29f0866`) so that Qt no longer accepts those units and compiles the patched source text at run time instead.

These three single-byte changes are not assigned one-to-one to the individual QML patches, so they are kept together with them in one module and applied as a set.

### Safety properties

- **Same length everywhere**: no patch changes the size of the file or moves any other data.
- **Exact match required**: each patch records the SHA-256 of the original bytes, and the build refuses to apply it to anything else.
- **Declared ranges**: `module.json` lists all eight byte ranges. The NexusCore claim system stops the build if another module declares an overlapping range of `/usr/Evil/Evil`.
- **No third-party content**: only hashes and replacement bytes are stored in the repository.
