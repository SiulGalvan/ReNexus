#!/bin/sh
# hr-rescue-restore.sh - lo llama runevil justo antes de iniciar Evil (despues de su primer arranque limpio).
# Si "Volver v3" dejo pendiente la restauracion, instala la evil.db del paquete (sobre la de fabrica).
# Nunca bloquea el arranque.
SRC=${HR_SRC:-/usr/Evil/rescue}
AZ=${HR_AZ:-/media/az01-internal}
SQLITE=${HR_SQLITE:-/usr/Evil/Scripts/mx5bridge-sqlite3}
FLAG=$AZ/hr-rescue.restore
log() { echo "hr-rescue-restore: $1"; logger -t hr-rescue -- "$1" 2>/dev/null; }

[ -f "$FLAG" ] || exit 0
ID=$(cat "$SRC/ID" 2>/dev/null)
[ "$(cat "$FLAG" 2>/dev/null)" = "$ID" ] || { log "marca de otro paquete: se ignora"; rm -f "$FLAG"; exit 0; }
[ -f "$SRC/evil.db.sha256" ] && [ -f "$SRC/evil.db.000" ] || { rm -f "$FLAG"; exit 0; }
DST=$AZ/Evil/evil.db
mkdir -p "$AZ/Evil"
# la evil.db viene comprimida (xz) en trozos evil.db.000, .001, ... y el sha256 de la base ya descomprimida en evil.db.sha256
want=$(cut -d' ' -f1 "$SRC/evil.db.sha256")
if cat "$SRC"/evil.db.[0-9][0-9][0-9] | xzcat > "$DST.new" 2>/dev/null; then
	got=$(sha256sum "$DST.new" | cut -d' ' -f1)
	ok=1
	[ "$got" = "$want" ] || { ok=0; log "la evil.db armada no coincide con su sha256: se descarta"; }
	if [ "$ok" = 1 ] && [ -x "$SQLITE" ]; then
		chk=$("$SQLITE" "$DST.new" "pragma integrity_check" 2>/dev/null | head -n 1)
		[ -z "$chk" ] || [ "$chk" = "ok" ] || { ok=0; log "la evil.db del paquete no paso la verificacion ($chk)"; }
	fi
	chmod 644 "$DST.new" 2>/dev/null
	rm -f "$DST-wal" "$DST-shm"
	if [ "$ok" = 1 ] && mv "$DST.new" "$DST"; then
		log "evil.db del paquete instalada (sha256 verificado)"
	else
		rm -f "$DST.new"; log "se conserva la base de fabrica"
	fi
else
	rm -f "$DST.new"; log "no se pudo armar la evil.db (disco lleno?): se conserva la base de fabrica"
fi
rm -f "$FLAG"
sync
exit 0
