#!/bin/sh
# mx5-return27-early.sh - se ejecuta MUY temprano (antes de montar los overlays de /etc y /var).
# Aparta los overlays que dejó la 5.x en /media/az01-internal/system a pre-2.7-<ID>/system/ (se mueve, no se borra).
# Una sola vez por paquete (marca /media/az01-internal/mx5return27.early). Nunca bloquea el arranque.
SRC=${MX5R_SRC:-/usr/Evil/return27}
AZ=${MX5R_AZ:-/media/az01-internal}
MARK=$AZ/mx5return27.early
log() { echo "mx5return27-early: $1"; logger -t mx5return27 -- "$1" 2>/dev/null; }
[ -f "$SRC/ID" ] || exit 0
ID=$(cat "$SRC/ID" 2>/dev/null); [ -n "$ID" ] || exit 0
[ "$(cat "$MARK" 2>/dev/null)" = "$ID" ] && exit 0
[ -d "$AZ/system" ] || { echo "$ID" > "$MARK"; exit 0; }
PRE="$AZ/pre-2.7-$ID"
for ov in etc/overlay etc/.work var/overlay var/.work; do
	[ -e "$AZ/system/$ov" ] || [ -L "$AZ/system/$ov" ] || continue
	mkdir -p "$PRE/system/$(dirname "$ov")"
	if mv "$AZ/system/$ov" "$PRE/system/$ov" 2>/dev/null; then log "apartado system/$ov"; else log "NO se pudo apartar system/$ov"; fi
done
echo "$ID" > "$MARK"
sync
exit 0
