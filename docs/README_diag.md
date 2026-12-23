# diag — diagnostics and a safety copy of your presets

Version 0.8.1 · build order 30

## Quick guide

**What it does.**
1. **Makes a safety copy of your presets database (`evil.db`)** the first time the pedal starts on this firmware.
2. **Records how the pedal is running** (memory, processor load, temperature, audio, USB, network) and saves the reports on the pedal's USB disk, so you can read them from your computer.
3. Adds the `sqlite3` tool to the pedal, which is useful for inspecting databases.

All of this is read-only: the module never changes your presets or settings.

**What you need.** The `sqlite3` file for the pedal (an ARM static build; the builder checks its SHA-1 is `de835699d712c564a69c135e7cbeefa132c5db2d`). You pass it when building: `python -m renexus build ... --sqlite3 <file>`.

**Where to find things.**

| Item | Location |
|---|---|
| Safety copy of `evil.db` | on the pedal: `/data/Evil/backup_pre_fw/` (`evil.db`, `SHA256.txt`, `backup.log`) |
| Reports | on the **HeadRush** USB disk, in the folder `mx5_diag` |

The reports in `mx5_diag`:

| File | Content |
|---|---|
| `diag_boot.txt` (`diag_prev.txt` = previous boot) | A system snapshot soon after boot and another about a minute after Evil has loaded, plus the kernel and system logs. |
| `log_boot.csv` (`log_prev.csv`) | One line per second: memory, processor use per core, frequency, temperature, and Evil's memory. |
| `ext_boot/` (`ext_prev/`) | Detailed CSV files: busiest threads, system counters, interrupts, memory per process, and configuration snapshots. |

**Using it.** Start the pedal, use it normally, then connect it to your computer in USB-disk mode and open the `mx5_diag` folder. The reports are rewritten while the pedal runs; the previous boot's version is kept next to the current one. When you ask someone for help, send those files.

**Privacy note.** Reports contain system information such as the kernel command line, which can include the device's serial number. Review or filter the files before sharing them publicly.

## How it works

### Installed files

| Path | Purpose |
|---|---|
| `/usr/bin/sqlite3` | The static ARM `sqlite3` supplied by the user (checked by SHA-1 at build time). |
| `/usr/sbin/mx5-backup-evildb` + `mx5-backup-evildb.service` | One-time safety copy of `evil.db`. |
| `/usr/sbin/mx5-diag-dump` + `mx5-diag.service` | Boot-time system snapshot report. |
| `/usr/sbin/mx5-diag-log` + `mx5-diag-log.service` | Per-second continuous log. |
| `/usr/sbin/mx5-diag-ext` + `mx5-diag-ext.service` | Expanded diagnostics. |

Each service is enabled by a link in `multi-user.target.wants`.

### mx5-backup-evildb

A `oneshot` service that runs before `evil.service`, after `/data` is mounted. If `/data/Evil/evil.db` exists, it creates `/data/Evil/backup_pre_fw/`. If `evil.db` is already there, nothing is done ("backup already exists"). Otherwise it copies to `evil.db.tmp`, syncs, compares the SHA-256 of source and copy, and only if they match renames the copy to `evil.db` and writes `SHA256.txt`. A mismatch deletes the temporary file and logs an error. The source file is only read, never modified or deleted. Everything is logged in `backup.log`.

### mx5-diag-dump

Writes a snapshot to `/tmp`, then waits (up to 300 s) for the HeadRush disk (`/data/Evil/usb_mnt`) to be mounted, waits 60 more seconds for Evil to load, and takes a second snapshot plus the last 400 lines of `dmesg` and the last 200 warning-or-worse journal lines. A snapshot contains: meminfo, `free`, load, kernel command line, `uname`, device-tree model and memory, `top` by memory, `df`, relevant mounts, Evil's state, failed units, sound cards, `/dev/snd`, USB gadget state, temperatures, CPU frequency and loaded modules. The result is copied to `/data/Evil/mx5_diag.txt`. If the HeadRush disk is mounted, the file is also written to `mx5_diag/diag_boot.txt` there and the previous one is moved to `diag_prev.txt`. The copy on the HeadRush disk is made only while `/data/Evil/usb_mnt` is mounted; the local copy is always made.

### mx5-diag-log

Samples once per second for `DUR` seconds (default 14400 = 4 h). Columns: `up, memfree_kB, cached_kB, anon_kB, mlocked_kB, commit_kB, cpu_tot, cpu0–cpu3, load1, freq_kHz, temp_mC, evil_rss_kB, evil_vsz_kB, rt_throttle` (`rt_throttle` counts "RT throttling" lines in `dmesg`, checked every 10 s). CPU percentages come from deltas of `/proc/stat`. Every 20 s the file is copied to `/data/Evil/mx5_log.csv` and, when the HeadRush disk is mounted, to `mx5_diag/log_boot.csv` (the previous run is moved to `log_prev.csv` once per boot). The service runs with `Nice=19` and idle I/O priority.

### mx5-diag-ext

Runs for `DUR` seconds (default 4 h) at idle CPU and I/O priority, sampling every 5 s:

- `ext_threads.csv` — the 12 threads using the most CPU (thread id, name, % of one core, core, scheduling policy, real-time priority, nice).
- `ext_sys.csv` — epoch time, CPU frequency and governor, temperatures, pressure-stall (PSI) averages for CPU and memory, context switches and interrupts per interval, `usb0` state and byte counters, UDC state, audio xrun counter, page-fault, swap and OOM-kill counters.
- `ext_irq.csv` — the 8 interrupts that fired most and how they are spread over the four cores.
- `ext_mem.csv` — every 30 s, the 12 processes with the most resident memory (RSS, anonymous, shared, swap).
- `sys_info.txt` — at 30 s and at 10 min (kept as `sys_info_t30s.txt` and `sys_info_t600s.txt`): CPU governor and frequencies, real-time scheduler limits, VM sysctls, real-time threads, interrupt affinity, processes, running and failed services, network, USB gadget and host state, audio, mounts and disk usage, temperatures.
- `dmesg.txt` and `journal_warn.txt` — refreshed every 5 minutes.

Every 30 s the files are copied to `/data/Evil/mx5_ext/` and, when the HeadRush disk is mounted, to `mx5_diag/ext_boot/` (the previous run's folder is rotated to `ext_prev/`).

### Resource use

All logging services run at the lowest priority (`Nice=19`; `mx5-diag-ext` uses the idle CPU scheduling class) and only read from `/proc` and `/sys`, so they do not compete with audio processing.
