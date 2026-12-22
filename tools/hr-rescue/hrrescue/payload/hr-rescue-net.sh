#!/bin/sh
# hr-rescue-net.sh - canal de diagnostico TEMPORAL: red USB (RNDIS, NCM o ECM) + consola de root.
# Pedalera 192.168.7.1/24 ; el PC debe tener 192.168.7.2/24 fija. Consola en el puerto 2323, SIN contrasena:
# solo se alcanza por el cable USB. Para uso normal hay que reinstalar un firmware sin esta opcion.
SRC=${HR_SRC:-/usr/Evil/rescue}
LOG=/tmp/hr-rescue-net.log
exec >>$LOG 2>&1
MODE=$(cat "$SRC/netmode" 2>/dev/null)
case "$MODE" in rndis|ncm|ecm) ;; *) MODE=ncm;; esac
echo "== hr-rescue-net modo=$MODE up=$(cut -d' ' -f1 /proc/uptime)"
UDC=ff580000.usb
CFG=/sys/kernel/config/usb_gadget
G=$CFG/hrrescue
mountpoint -q /sys/kernel/config || mount -t configfs none /sys/kernel/config
# mismo paso que runevil: el puerto USB debe estar en "external"
if [ -e /sys/devices/platform/usb-mux/state ]; then
	echo "usb-mux: $(cat /sys/devices/platform/usb-mux/state)"
	[ "$(cat /sys/devices/platform/usb-mux/state)" = internal ] && echo external > /sys/devices/platform/usb-mux/state
fi
modprobe libcomposite 2>/dev/null
for g in "$CFG"/*; do
	[ -d "$g" ] || continue
	[ "$g" = "$G" ] && continue
	echo "" > "$g/UDC" 2>/dev/null && echo "liberado $g"
done
mkdir -p "$G" || exit 0
cd "$G" || exit 0
case "$MODE" in rndis) PID=0x5E01;; ecm) PID=0x5E02;; ncm) PID=0x5E03;; esac
echo 0x1209 > idVendor; echo $PID > idProduct; echo 0x0100 > bcdDevice
echo 0xEF > bDeviceClass; echo 0x02 > bDeviceSubClass; echo 0x01 > bDeviceProtocol
mkdir -p strings/0x409 configs/c.1/strings/0x409
echo HeadRush > strings/0x409/manufacturer
echo "HR Rescue" > strings/0x409/product
echo rescue0001 > strings/0x409/serialnumber
echo "$MODE" > configs/c.1/strings/0x409/configuration
echo 100 > configs/c.1/MaxPower
mkdir functions/$MODE.usb0
echo 00:11:22:33:44:51 > functions/$MODE.usb0/host_addr
echo 02:11:22:33:44:52 > functions/$MODE.usb0/dev_addr
if [ "$MODE" = rndis ]; then
	echo 1 > os_desc/use
	echo 0xcd > os_desc/b_vendor_code
	echo MSFT100 > os_desc/qw_sign
	echo RNDIS > functions/rndis.usb0/os_desc/interface.rndis/compatible_id
	echo 5162001 > functions/rndis.usb0/os_desc/interface.rndis/sub_compatible_id
fi
ln -s functions/$MODE.usb0 configs/c.1
[ "$MODE" = rndis ] && ln -s configs/c.1 os_desc
echo "$UDC" > UDC && echo "UDC ok: $(cat /sys/class/udc/$UDC/state 2>/dev/null)" || echo "UDC FALLO"
IF=$(cat functions/$MODE.usb0/ifname 2>/dev/null)
echo "ifname=$IF"
if [ -n "$IF" ]; then
	ip addr add 192.168.7.1/24 dev "$IF"
	ip link set "$IF" up
fi
echo '2323 stream tcp nowait root /bin/sh sh -i' > /tmp/hr-rescue-inetd.conf
inetd /tmp/hr-rescue-inetd.conf && echo "inetd ok"
exit 0
