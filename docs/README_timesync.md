# timesync (beta) — help the pedal's clock sync when it gets online

Version 0.1.1 · build order 40 · beta

## Quick guide

**What it does.** HeadRush Cloud logins, and any secure (HTTPS) connection, depend on the pedal knowing the correct date and time. If the clock is wrong, a login can hang on "loading" and end with "session closed", while other online features keep working. This module helps the pedal get the right time as soon as it has internet, and then steps out of the way:

- When the pedal has a network route, it makes sure the pedal's built-in time service keeps asking internet time servers, and retries by itself if the first attempts fail.
- As soon as the time is confirmed by a time server, the module stops the time service. For the rest of that session the pedal does not ask for the time again.

**What it does not do.** It does not touch the clock at start-up, and it does not store the time anywhere. The pedal keeps its own time locally.

**What you need to do.** Nothing. Connect the pedal to your computer with the USB cable and make sure it has internet through it (see the `nexusnet` module). Within a minute or two of getting internet, the time is corrected.

**Checking it.** The module writes a short log to `/data/Evil/nexus-time.log`. A line saying "hora validada por NTP" (time validated by NTP) means the clock was set from the internet and the time service was stopped until the next start.

**Good to know.**
- The time is set in UTC. The module does not change the time zone.
- Without internet, nothing can be corrected, and the module keeps waiting and retrying quietly.
- This module is a beta: its behavior may change in later versions.

## How it works

### Installed files

| Path | Purpose |
|---|---|
| `/usr/sbin/nexus-time` | Script with one command, `daemon`. |
| `/usr/lib/systemd/system/nexus-time.service` (+ link in `multi-user.target.wants`) | Runs the daemon at boot (low priority, restarted only if it fails). |
| `/etc/systemd/timesyncd.conf` | Replaces the stock file with the NTP settings below. |

The root filesystem is mounted read-only, so the only thing the script writes is its log in `/data/Evil/`.

### NTP configuration

The firmware already runs `systemd-timesyncd`, but with the stock configuration. The module sets:

```
[Time]
NTP=time.cloudflare.com pool.ntp.org
FallbackNTP=time1.google.com time2.google.com 162.159.200.1 162.159.200.123
ConnectionRetrySec=10
```

The two fallback IP addresses let synchronization work even when name resolution is not ready yet. `ConnectionRetrySec=10` makes `systemd-timesyncd` retry every 10 seconds after a failed attempt.

### `nexus-time daemon`

Wakes every 30 seconds:

1. If `systemd-timesyncd` reports that it is synchronized (the marker file `/run/systemd/timesync/synchronized` exists), the daemon logs the validated time, stops `systemd-timesyncd` and exits. The service is not restarted (it only restarts on failure), and `systemd-timesyncd` stays stopped until the next boot, so the time is not requested again in that session.
2. If it is not synchronized and the pedal has a default route, the daemon counts unsynchronized time. After 60 s it restarts `systemd-timesyncd` to force a new attempt. This repeats every 60 s for five attempts, then every 10 minutes. Without a default route nothing is restarted.

The log `/data/Evil/nexus-time.log` is trimmed to its last 200 lines when it passes 50 KB.

### Interaction with other modules

`nexusnet` provides the network route and the DNS servers that `systemd-timesyncd` uses, and `dns-no-dnssec` makes name resolution work behind Windows connection sharing. The module owns only the four paths listed in `module.json`; the build stops with a conflict message if another module declares any of them.
