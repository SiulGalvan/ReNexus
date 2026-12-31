# block-ota — stop the pedal from installing official updates by itself

Version 0.1.0 · build order 70 · always included

## Quick guide

**What it does.** The pedal's software checks a HeadRush update server and, when it finds a newer firmware, offers to download and install it. An official update would overwrite Renexus. This module makes that check find nothing, so the pedal never offers or downloads an official update.

**What you need to do.** Nothing. It is always included in every package that Renexus builds, it has no settings, and it cannot be unticked in the menu.

**Good to know.**
- To move to a newer firmware, build a new Renexus package for it; do not use the pedal's own update option.
- It does not stop you from flashing an official updater by hand with a USB cable.
- With this module the pedal can show that an update check failed. That is expected.

## How it works

The module appends two lines to `/etc/hosts`, which is part of the read-only root filesystem:

```
127.0.0.1	autoupdate.headrushfx.com
::1		autoupdate.headrushfx.com
```

Evil asks `http://autoupdate.headrushfx.com/headrush.xml` for the latest firmware version. With the name pointing to the pedal itself, the request is refused and no version is ever reported. `systemd-resolved` and the `files` entry of `nsswitch.conf` both read `/etc/hosts`. If the lines are already there, nothing is changed.

The module declares only `/etc/hosts` in `module.json`; the build stops with a conflict message if another module declares the same path.

That same server also hosts a content list (`contentlist-webp.json`) that the pedal fetches, so that list is blocked too. If you notice missing images or content, report it.
