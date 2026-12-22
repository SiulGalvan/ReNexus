#!/bin/sh
# mx5-diag-net.sh - canal de diagnostico (TEMPORAL): red USB NCM + consola de root en el puerto 2323.
# Pedalera 192.168.7.1/24 ; PC debe tener 192.168.7.2/24 fija. Sin contrasena: solo accesible por el cable USB.
LOG=/tmp/mx5diag-net.log
exec >>$LOG 2>&1
echo "== mx5-diag-net $(date) up=$(cut -d' ' -f1 /proc/uptime)"
UDC=ff580000.usb
CFG=/sys/kernel/config/usb_gadget
G=$CFG/mx5d
mountpoint -q /sys/kernel/config || mount -t configfs none /sys/kernel/config
# mismo paso que runevil: el puerto USB debe estar en "external"
if [ -e /sys/devices/platform/usb-mux/state ]; then
	echo "usb-mux: $(cat /sys/devices/platform/usb-mux/state)"
	[ "$(cat /sys/devices/platform/usb-mux/state)" = internal ] && echo external > /sys/devices/platform/usb-mux/state
fi
modprobe libcomposite 2>/dev/null
# liberar cualquier gadget previo que tenga el controlador
for g in "$CFG"/*; do
	[ -d "$g" ] || continue
	[ "$g" = "$G" ] && continue
	echo "" > "$g/UDC" 2>/dev/null && echo "liberado $g"
done
mkdir -p "$G" || exit 0
cd "$G" || exit 0
echo 0x1209 > idVendor; echo 0x5E03 > idProduct; echo 0x0100 > bcdDevice
echo 0xEF > bDeviceClass; echo 0x02 > bDeviceSubClass; echo 0x01 > bDeviceProtocol
mkdir -p strings/0x409 configs/c.1/strings/0x409
echo HeadRush > strings/0x409/manufacturer
echo "PB Diag NCM" > strings/0x409/product
echo diag0001 > strings/0x409/serialnumber
echo ncm > configs/c.1/strings/0x409/configuration
echo 100 > configs/c.1/MaxPower
mkdir functions/ncm.usb0
echo 00:11:22:33:44:51 > functions/ncm.usb0/host_addr
echo 02:11:22:33:44:52 > functions/ncm.usb0/dev_addr
ln -s functions/ncm.usb0 configs/c.1
echo "$UDC" > UDC && echo "UDC ok: $(cat /sys/class/udc/$UDC/state 2>/dev/null)" || echo "UDC FALLO"
IF=$(cat functions/ncm.usb0/ifname 2>/dev/null)
echo "ifname=$IF"
if [ -n "$IF" ]; then
	ip addr add 192.168.7.1/24 dev "$IF"
	ip link set "$IF" up
fi
echo '2323 stream tcp nowait root /bin/sh sh -i' > /tmp/mx5diag-inetd.conf
inetd /tmp/mx5diag-inetd.conf && echo "inetd ok"
exit 0
