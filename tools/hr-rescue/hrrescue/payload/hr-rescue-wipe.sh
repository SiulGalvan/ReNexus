#!/bin/sh
# hr-rescue-wipe.sh - "Volver v3": borra TODO el contenido de la particion de datos (/media/az01-internal).
# Se ejecuta MUY temprano (antes de montar los overlays de /etc y /var), una sola vez por paquete.
# Borra de verdad (no mueve): asi libera espacio aunque la particion este llena. Nunca bloquea el arranque.
# Conserva lost+found y las marcas hr-rescue.*; systemd recrea lo que necesita (overlays) y runevil
# hace un primer arranque limpio (base de fabrica, IR, logo, disco USB nuevo).
SRC=${HR_SRC:-/usr/Evil/rescue}
AZ=${HR_AZ:-/media/az01-internal}
MARK=$AZ/hr-rescue.wipe
log() { echo "hr-rescue-wipe: $1"; logger -t hr-rescue -- "$1" 2>/dev/null; }

[ -f "$SRC/wipe" ] || exit 0
ID=$(cat "$SRC/ID" 2>/dev/null)
[ -n "$ID" ] || exit 0
[ -d "$AZ" ] || exit 0
# solo sobre la particion de datos montada (nunca sobre el directorio vacio de un tmpfs)
if [ -z "$HR_NOMNT" ]; then
	mountpoint -q "$AZ" || { log "$AZ no esta montado: se omite"; exit 0; }
fi
[ "$(cat "$MARK" 2>/dev/null)" = "$ID" ] && exit 0

log "inicio ($ID); libre antes: $(df -k "$AZ" 2>/dev/null | awk 'NR==2{print $4" KiB"}')"
bad=0
for p in "$AZ"/.[!.]* "$AZ"/..?* "$AZ"/*; do
	[ -e "$p" ] || [ -L "$p" ] || continue
	case "${p##*/}" in lost+found|hr-rescue.*) continue;; esac
	rm -rf -- "$p" 2>/dev/null
	if [ -e "$p" ] || [ -L "$p" ]; then bad=$((bad + 1)); log "NO se pudo borrar $p"; fi
done
log "libre despues: $(df -k "$AZ" 2>/dev/null | awk 'NR==2{print $4" KiB"}'); fallos: $bad"
if [ "$bad" -eq 0 ]; then
	[ -f "$SRC/evil.db.sha256" ] && echo "$ID" > "$AZ/hr-rescue.restore"
	echo "$ID" > "$MARK"
	log "listo"
else
	log "quedaron elementos sin borrar: se reintentara en el proximo arranque"
fi
sync
exit 0
