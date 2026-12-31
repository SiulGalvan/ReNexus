# nexusnet — USB network for the MX5

Version 0.9.0 · build order 20

## Quick guide

**What it does.** Once installed, your MX5 shows up on your computer as a small network adapter when you plug it in with the USB cable. This gives your computer a way to talk to the pedal (for example over SSH), and it lets the pedal use your computer's internet connection (for HeadRush Cloud, for example).

**What you need.** The MX5 connected to your computer with the USB cable. Nothing else, in the default setup.

**Using it.**
1. Install the firmware as usual and let the MX5 start.
2. Connect the USB cable. About half a minute after the pedal boots, a new network adapter appears on your computer.
3. The pedal can be reached at **192.168.7.1**. When you use Windows "Internet Connection Sharing", it is also reachable at **192.168.137.2**.

**Choosing the connection type.** Different computers prefer different USB network types. The type is chosen when the package is built (in Renexus Menu, the *USB network mode* box that appears when `nexusnet` is ticked; on the command line, `--net-mode`), and it is `rndis` by default. You can change it later without rebuilding by creating a one-line text file named `mx5net.mode`, which takes priority over the built-in choice:

| Your computer | Put this in the file |
|---|---|
| Windows 10 | `rndis` |
| Windows 11 | `ncm` |
| macOS, Android | `ecm` |
| Not sure | `auto` (tries each type until traffic flows) |

Save the file in the root of the **HeadRush** USB disk that the pedal shows on your computer (USB-disk mode), or in `/data/Evil/mx5net.mode` on the pedal. The new type is applied while the pedal runs, as long as the HeadRush disk is mounted; otherwise it is applied the next time you reconnect the cable.

**Optional settings** go on the same line after the mode, for example: `ecm ip=10.234.36.254/24`

- `ip=A.B.C.D[/N]` adds a second fixed address to the pedal.
- `mac=legacy` or `mac=XX:XX:XX:XX:XX:XX` changes the hardware address the computer sees (useful if your system names the adapter oddly).

**Switches (create an empty file on the pedal's `/data/Evil/` folder):**

| File | Effect |
|---|---|
| `mx5net.noinet` | The pedal keeps its IP addresses but does not set up the internet route and DNS through your computer. |
| `mx5net.dhcp` | The pedal also asks for an address by DHCP (Android "Ethernet tethering", a router, etc.). |

**If something goes wrong.** A log of network events is kept in `/data/Evil/mx5net.log` (it survives reboots and never grows beyond about 100 KB).

## How it works

### Files installed on the pedal

| Path | Purpose |
|---|---|
| `/usr/Evil/Scripts/mx5net-usb.sh` | Main script: creates and removes the USB network gadget and runs the background service. |
| `/usr/Evil/Scripts/mx5net-dhcp.script` | Hook used by `udhcpc` when DHCP is enabled. |
| `/usr/lib/systemd/system/mx5net.service` (+ link in `multi-user.target.wants`) | Starts the script as a service (`daemon` mode) at boot. |
| `/etc/NetworkManager/conf.d/90-mx5-usbnet.conf` | Tells NetworkManager not to manage `usb0` or the gadget's MAC address. |

It also inserts calls to the main script into four of Evil's own USB scripts (the insertions are anchored to exact text, so the build stops instead of guessing if the firmware changes):

- `usb-otg-audio-start.sh` — `mx5net-usb.sh evil-begin audio` before `modprobe configfs`
- `usb-otg-audio-stop.sh` — `mx5net-usb.sh evil-end` at the end
- `setup-mass-storage.sh` — `mx5net-usb.sh evil-begin storage` after `def_vars` is sourced
- `remove-mass-storage.sh` — `mx5net-usb.sh evil-end` at the end

### Sharing the USB port with Evil

The USB device controller (`ff580000.usb`) is used by Evil for USB audio and for the USB disk. The module never touches Evil's gadgets (`g1`, `g2`). Instead:

- `evil-begin` takes a lock, sets a flag and removes the network gadget so Evil can use the port.
- `evil-end` clears the flag.
- The `daemon` loop wakes every 3 s. If the flag is set or an Evil gadget exists, it does nothing. If the port is idle for two consecutive ticks, it creates the network gadget (`gadget_up`). After three consecutive failures it pauses for 120 s.
- The daemon waits 25 s after start before doing anything.

### The USB gadget

The gadget is named `mx5n` (vendor `0x1209`; product `0x5E01` RNDIS, `0x5E02` ECM, `0x5E03` NCM; manufacturer "HeadRush", product "MX5 USB-Net"). In RNDIS mode, Microsoft OS descriptors are enabled so Windows loads its built-in RNDIS driver automatically. The host-side MAC defaults to `00:11:22:33:44:51` (no "locally administered" bit, so Android names the interface `eth0`); the pedal side is `02:11:22:33:44:52`.

Once the gadget is up, the pedal's interface gets `192.168.7.1/24`, plus an optional fixed address from `ip=`.

### Mode file parsing

`mx5net.mode` is read from `/data/Evil/usb_mnt/mx5net.mode` (the HeadRush disk) first, then `/data/Evil/mx5net.mode`, and finally `/usr/Evil/mx5net.default`, the one-word file the build writes with the mode chosen for the package (`rndis`, `ecm`, `ncm` or `auto`; `rndis` if none was chosen). The first readable file whose first word is a valid mode (`rndis`, `ecm`, `ncm`, `auto`) wins. Keys are case-insensitive. Invalid `ip=` or `mac=` values are ignored and logged. Addresses starting with `0.`, `127.` or `255.`, or equal to the module's own addresses, are rejected; the prefix length must be 1–30. A MAC must be unicast and different from the pedal-side MAC.

When the mode changes while the gadget is up and the HeadRush disk is mounted, the daemon logs the change, removes the gadget and recreates it in the new mode.

### Auto mode

In `auto`, the daemon watches the received-packet counter of the gadget interface. If the computer has enumerated the pedal but no packet arrives for about 21 s (7 ticks), it rotates `rndis → ncm → ecm`. When traffic arrives, that mode is saved in `/data/Evil/mx5net.auto.last` and reused on the next boot.

### Internet through the computer

Whenever the interface comes up, the pedal also gets `192.168.137.2/24` (the address range used by Windows Internet Connection Sharing) and, unless `mx5net.noinet` exists:

- a default route via `192.168.137.1` with metric 900,
- DNS servers `192.168.137.1` and `1.1.1.1` for that interface, with the routing domain `~.` set through `resolvectl`.

If `mx5net.dhcp` exists, `udhcpc` also runs on the interface. The DHCP hook adds the leased address without removing `192.168.7.1`, installs a default route with metric 100, and sets DNS and the routing domain from the lease.

### Logging and diagnostics

- `/tmp/mx5ext/net.log` — full log in RAM (trimmed at 200 KB).
- `/data/Evil/mx5net.log` — persistent events only (trimmed to the last 400 lines when it passes 100 KB).
- `/tmp/mx5ext/nettest.log` — every ~60 s (20 ticks) while the gadget is up, a connectivity test: pings, DNS lookups of the HeadRush/inMusic service names, TCP connections to port 443, clock, routes, DNS settings and the list of TCP connections with their owning process. New outgoing connections are also recorded as they appear.

### Interaction with other modules

`dns-no-dnssec` makes name resolution work behind Windows connection sharing; `diag` includes these logs in its reports through the shared HeadRush disk.
