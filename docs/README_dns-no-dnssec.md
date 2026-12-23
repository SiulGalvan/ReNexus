# dns-no-dnssec — DNS that works behind Windows connection sharing

Version 0.8.1 · build order 60

## Quick guide

**What it does.** It makes the pedal's name lookups (turning `account.headrushfx.com` into an address) work reliably when the pedal reaches the internet through your Windows computer. Without it, HeadRush Cloud could hang while loading.

**What you need to do.** Nothing. It is applied automatically at install time and has no settings.

**Good to know.** It works together with the `nexusnet` module. If you use the pedal on a different kind of connection, nothing changes for you.

## How it works

The module replaces `/etc/systemd/resolved.conf` with exactly:

```
[Resolve]
DNSSEC=no
DNSOverTLS=no
```

`systemd-resolved` can validate answers with DNSSEC and can talk to DNS servers over TLS. Windows Internet Connection Sharing runs a simple DNS forwarder on `192.168.137.1` that supports neither. With validation enabled, `systemd-resolved` keeps retrying or discards answers it cannot validate, and applications that wait for a lookup (such as the HeadRush Cloud pages in Evil) stall. Turning both features off makes `systemd-resolved` accept plain DNS answers from the forwarder.

The file is replaced (it must already exist in the base firmware). Nothing else is touched. The module is declared in `module.json` as owning only `/etc/systemd/resolved.conf`; if another module declares the same path, the build stops with a conflict message.
