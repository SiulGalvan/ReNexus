#!/bin/sh
# mx5-return27.sh (v2) - primer arranque tras reinstalar la 2.7 sobre datos que dejó la 5.x.
# Lo llama /usr/Evil/Scripts/runevil antes de preparar los datos. Nunca bloquea el arranque (siempre sale con 0).
#
# Qué hace (una sola vez por paquete, comparando el ID de /usr/Evil/return27/ID con la marca):
#   1. Aparta overlays de sistema que la 5.x pudo dejar en /media/az01-internal/system
#      (etc/overlay, var/overlay y sus .work) a /media/az01-internal/pre-2.7-<ID>/system/.
#      Estos overlays sobreviven a flasheos/reseteos y pueden impedir que la 2.7 arranque.
#   2. Aparta TODO lo que dejó la 5.x en /media/az01-internal/Evil (menos usb.img, usb_mnt y new_usb_flag)
#      a /media/az01-internal/pre-2.7-<ID>/Evil/ (se mueve, no se borra).
#   3. Aparta new_usb_flag y usb.img de Evil/ a pre-2.7-<ID>/Evil/ para que la 2.7 recree
#      una imagen USB FAT limpia (evita conflicto de formato exfat/FAT dejado por 5.x).
#   4. Si el paquete trae evil.db del respaldo y pasa la verificación de integridad, lo instala.
#      Si no, runevil instala la base de fábrica (/usr/Evil/Content/evil.db) como en un arranque nuevo.
#   5. Si el paquete trae datos_Evil.tar.gz, los extrae en la carpeta de datos.
#   6. Escribe la marca /media/az01-internal/mx5return27.done con el ID.
SRC=${MX5R_SRC:-/usr/Evil/return27}
AZ=${MX5R_AZ:-/media/az01-internal}
SQLITE=${MX5R_SQLITE:-/usr/Evil/Scripts/mx5bridge-sqlite3}
EVIL=$AZ/Evil
MARK=$AZ/mx5return27.done

log() { echo "mx5return27: $1"; logger -t mx5return27 -- "$1" 2>/dev/null; }

[ -f "$SRC/ID" ] || exit 0
ID=$(cat "$SRC/ID" 2>/dev/null)
[ -n "$ID" ] || exit 0
[ "$(cat "$MARK" 2>/dev/null)" = "$ID" ] && exit 0
[ -d "$AZ" ] || { log "no existe $AZ, se omite"; exit 0; }

log "inicio v2 ($ID)"
PRE="$AZ/pre-2.7-$ID"
mkdir -p "$PRE"

# 1) (los overlays de /etc y /var se apartan antes, en mx5-return27-early.service)

# 2) Apartar datos de Evil dejados por 5.x (conservar usb_mnt; usb.img/new_usb_flag se tratan aparte).
mkdir -p "$EVIL"
mkdir -p "$PRE/Evil"
n=0
for p in "$EVIL"/.[!.]* "$EVIL"/..?* "$EVIL"/*; do
	[ -e "$p" ] || [ -L "$p" ] || continue
	case "$(basename "$p")" in usb.img|usb_mnt|new_usb_flag) continue;; esac
	if mv "$p" "$PRE/Evil/" 2>/dev/null; then n=$((n + 1)); else log "no se pudo apartar $p"; fi
done
log "$n elementos de Evil de la 5.x apartados en $PRE/Evil"

# 3) Apartar usb.img y new_usb_flag para forzar recreación limpia en FAT por la 2.7.
for f in usb.img new_usb_flag; do
	if [ -e "$EVIL/$f" ] || [ -L "$EVIL/$f" ]; then
		if mv "$EVIL/$f" "$PRE/Evil/$f" 2>/dev/null; then
			log "apartado $f (la 2.7 lo recreará limpio)"
		else
			log "no se pudo apartar $f"
		fi
	fi
done

# 4) Restaurar evil.db del respaldo (o dejar que runevil use la base de fábrica).
if [ -f "$SRC/evil.db" ]; then
	chk=$("$SQLITE" "$SRC/evil.db" "pragma integrity_check" 2>/dev/null | head -n 1)
	if [ "$chk" = "ok" ] && cp "$SRC/evil.db" "$EVIL/evil.db"; then
		log "evil.db del respaldo instalado"
	else
		rm -f "$EVIL/evil.db"
		log "evil.db del respaldo NO pasó la verificación ($chk): se usará la base de fábrica"
	fi
else
	log "sin evil.db en el paquete: se usará la base de fábrica"
fi

# 5) Extraer datos adicionales opcionales.
if [ -f "$SRC/datos_Evil.tar.gz" ]; then
	if tar -xzf "$SRC/datos_Evil.tar.gz" -C "$EVIL"; then
		log "datos del respaldo extraídos"
	else
		log "ERROR extrayendo los datos del respaldo (se sigue igual)"
	fi
fi

echo "$ID" > "$MARK"
sync
log "listo"
exit 0
