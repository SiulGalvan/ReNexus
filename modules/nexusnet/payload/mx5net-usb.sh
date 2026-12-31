#!/bin/sh
# MX5 USB-Net 0.8.1 (= 0.8.0 + MAC del host sin bit local por defecto + IP fija opcional + log persistente).
# Gadget propio de red cuando Evil no usa el puerto USB.
# Modos: rndis (por defecto en v6: Windows 10), ecm (macOS/Linux), ncm (macOS, Windows 11, Linux), rndis (Windows 10).
# El modo se elige con un archivo de texto de UNA LINEA: mx5net.mode   ->   <modo> [ip=A.B.C.D[/N]] [mac=legacy|XX:XX:XX:XX:XX:XX]
#   ejemplo:  ecm ip=10.234.36.254/24      (las opciones se aplican al reconectar el USB; el modo, tambien en caliente)
#   - en la raiz del disco "HeadRush" (visible en el PC en modo disco USB), o
#   - en /data/Evil/mx5net.mode (por SSH).
#   mx5net-usb.sh evil-begin [audio|storage]   Evil va a usar el USB: baja el gadget de red
#   mx5net-usb.sh evil-end                     Evil libero el USB
#   mx5net-usb.sh daemon                       servicio de fondo (systemd: mx5net.service)
# Patron tomado del MX5 Bridge (mx5bridge-usb.sh), sin tocar los gadgets g1/g2 de Evil.
CFG=/sys/kernel/config/usb_gadget
G=$CFG/mx5n
UDC_NAME=ff580000.usb
LOCK=/tmp/mx5net.lock
FLAG=/tmp/mx5net.evil-usb
MODECUR=/tmp/mx5net.mode.cur
USBMNT=/data/Evil/usb_mnt
LOGD=/tmp/mx5ext
LOG=$LOGD/net.log
PLOG=/data/Evil/mx5net.log      # log persistente (sobrevive al reinicio); solo eventos, tope ~100 KB
VER=0.8.1
MACDEF=00:11:22:33:44:51        # MAC que ve el host: SIN bit 'administrada localmente' (Android nombra eth0 y no usb0)
MACLEG=02:11:22:33:44:51        # la de versiones <= 0.8.0 (mac=legacy)
MACDEV=02:11:22:33:44:52        # MAC del lado de la MX5
IPADDR=192.168.7.1
DEFMODE=rndis            # solo si no hay ningun archivo de modo; el instalador deja el elegido en /usr/Evil/mx5net.default
IPINET=192.168.137.2     # IP de la MX5 en la red de 'Compartir conexion' (ICS) de Windows
GWINET=192.168.137.1     # el PC en esa red
DNSINET="192.168.137.1 1.1.1.1"
NOINET=/data/Evil/mx5net.noinet   # si existe este archivo, no se toca ruta/DNS
TESTLOG=$LOGD/nettest.log
TICKS=0
DHCPF=/data/Evil/mx5net.dhcp          # si existe: ademas pide IP por DHCP (telefono Android con 'Ethernet tethering', router, etc.)
DHCPS=/usr/Evil/Scripts/mx5net-dhcp.script
DHCPPID=/tmp/mx5net.udhcpc.pid
AUTOF=/data/Evil/mx5net.auto.last     # ultimo modo con el que llego trafico (solo modo 'auto')
AUTOCUR=/tmp/mx5net.auto.cur          # modo que se esta probando en este arranque (solo modo 'auto')
RX0=/tmp/mx5net.rx0
AUTOT=0

log() {
  logger -t mx5net -- "$*"
  mkdir -p "$LOGD" 2>/dev/null
  echo "$(cut -d' ' -f1 /proc/uptime) $*" >> "$LOG" 2>/dev/null
  [ "$(wc -c < "$LOG" 2>/dev/null || echo 0)" -gt 200000 ] && tail -n 200 "$LOG" > "$LOG.t" && mv -f "$LOG.t" "$LOG"
  if [ -d /data/Evil ]; then
    echo "$(cut -d' ' -f1 /proc/uptime) $*" >> "$PLOG" 2>/dev/null
    [ "$(wc -c < "$PLOG" 2>/dev/null || echo 0)" -gt 100000 ] && tail -n 400 "$PLOG" > "$PLOG.t" && mv -f "$PLOG.t" "$PLOG"
  fi
  return 0
}

# Valor de la opcion $1 (clave=valor) de la linea de mx5net.mode: se usa el primer archivo legible cuya primera
# palabra sea un modo valido (el mismo que elige read_mode). Imprime vacio si no hay.
read_opt() {
  _k="$1"
  for f in "$USBMNT/mx5net.mode" /data/Evil/mx5net.mode /usr/Evil/mx5net.default; do
    [ -r "$f" ] || continue
    _l=""; read -r _l < "$f" 2>/dev/null
    _l=$(echo "$_l" | tr -d '\r' | tr 'A-Z' 'a-z')
    set -- $_l
    case "$1" in
      ecm|ncm|rndis|auto)
        shift
        for _t in "$@"; do
          case "$_t" in "$_k="*) echo "${_t#*=}"; return 0 ;; esac
        done
        return 0 ;;
    esac
  done
  return 0
}

# MAC 'xx:xx:xx:xx:xx:xx' valida: unicast (bit multicast apagado) y distinta de la del lado de la MX5.
valid_mac() {
  echo "$1" | grep -Eq '^([0-9a-f]{2}:){5}[0-9a-f]{2}$' || return 1
  [ "$1" = "$MACDEV" ] && return 1
  _b=${1%%:*}
  [ $(( 0x$_b & 1 )) -eq 0 ]
}

# MAC del host a usar: por defecto $MACDEF; mac=legacy -> $MACLEG; mac=<valida> -> esa; otra cosa -> $MACDEF (y se anota).
pick_mac() {
  _m=$(read_opt mac)
  case "$_m" in
    "") echo "$MACDEF" ;;
    legacy) echo "$MACLEG" ;;
    *) if valid_mac "$_m"; then echo "$_m"; else log "mac=$_m no valida, uso $MACDEF"; echo "$MACDEF"; fi ;;
  esac
}

# IP fija opcional (ip=A.B.C.D o ip=A.B.C.D/N, N=1..30; por defecto /24). Imprime A.B.C.D/N o nada.
pick_ip() {
  _i=$(read_opt ip)
  [ -n "$_i" ] || return 0
  case "$_i" in */*) _a=${_i%%/*}; _n=${_i#*/} ;; *) _a=$_i; _n=24 ;; esac
  if echo "$_a" | grep -Eq '^[0-9]{1,3}(\.[0-9]{1,3}){3}$' && echo "$_n" | grep -Eq '^[0-9]{1,2}$' \
     && [ "$_n" -ge 1 ] && [ "$_n" -le 30 ]; then
    _ok=1
    for _o in $(echo "$_a" | tr '.' ' '); do [ "$_o" -le 255 ] || _ok=0; done
    case "$_a" in 0.*|127.*|255.*|"$IPADDR"|"$IPINET") _ok=0 ;; esac
    [ $_ok -eq 1 ] && { echo "$_a/$_n"; return 0; }
  fi
  log "ip=$_i no valida, se ignora"
  return 0
}

# Imprime el modo pedido (ecm|ncm|rndis); si no hay archivo valido, el modo por defecto.
read_mode() {
  for f in "$USBMNT/mx5net.mode" /data/Evil/mx5net.mode /usr/Evil/mx5net.default; do
    [ -r "$f" ] || continue
    M=""
    read -r M rest < "$f" 2>/dev/null
    M=$(echo "$M" | tr -d '\r' | tr 'A-Z' 'a-z')
    case "$M" in
      ecm|ncm|rndis) echo "$M"; return 0 ;;
      auto)
        for g in "$AUTOCUR" "$AUTOF"; do
          [ -r "$g" ] || continue
          A=""; read -r A rest < "$g" 2>/dev/null
          case "$A" in ecm|ncm|rndis) echo "$A"; return 0 ;; esac
        done
        echo "$DEFMODE"; return 0 ;;
    esac
  done
  echo "$DEFMODE"
}

# 0 si el archivo mx5net.mode pide 'auto'
want_auto() {
  for f in "$USBMNT/mx5net.mode" /data/Evil/mx5net.mode /usr/Evil/mx5net.default; do
    [ -r "$f" ] || continue
    M=""; read -r M rest < "$f" 2>/dev/null
    M=$(echo "$M" | tr -d '\r' | tr 'A-Z' 'a-z')
    case "$M" in auto) return 0 ;; ecm|ncm|rndis) return 1 ;; esac
  done
  return 1
}

# Modo 'auto': si el PC enumera la MX5 pero no llega ningun paquete por la interfaz (~21 s), rota rndis -> ncm -> ecm.
# Cuando llega trafico, guarda ese modo para el proximo arranque.
auto_check() {
  [ "$(cat /sys/class/udc/$UDC_NAME/state 2>/dev/null)" = configured ] || { AUTOT=0; return 0; }
  _if=$(gadget_netdev) || return 0
  _rx=$(cat /sys/class/net/$_if/statistics/rx_packets 2>/dev/null || echo 0)
  _r0=$(cat "$RX0" 2>/dev/null || echo 0)
  _cur=$(cat "$MODECUR" 2>/dev/null)
  [ -n "$_cur" ] || return 0
  if [ "$_rx" -gt "$_r0" ]; then
    if [ "$(cat "$AUTOF" 2>/dev/null)" != "$_cur" ]; then echo "$_cur" > "$AUTOF"; log "auto: trafico en modo $_cur, guardado"; fi
    AUTOT=0; return 0
  fi
  AUTOT=$((AUTOT + 1))
  if [ $AUTOT -ge 7 ]; then
    case "$_cur" in rndis) _n=ncm ;; ncm) _n=ecm ;; *) _n=rndis ;; esac
    echo "$_n" > "$AUTOCUR"; AUTOT=0
    log "auto: sin trafico en $_cur, pruebo $_n"
    gadget_down
  fi
  return 0
}


tlog() {
  mkdir -p "$LOGD" 2>/dev/null
  echo "$(cut -d' ' -f1 /proc/uptime) $*" >> "$TESTLOG" 2>/dev/null
  [ "$(wc -c < "$TESTLOG" 2>/dev/null || echo 0)" -gt 300000 ] && tail -n 400 "$TESTLOG" > "$TESTLOG.t" && mv -f "$TESTLOG.t" "$TESTLOG"
  return 0
}

# Segunda IP (siempre) + ruta por defecto + DNS hacia el PC (Windows ICS usa 192.168.137.1).
# Con el archivo $NOINET solo se omiten la ruta y el DNS (la IP se mantiene para poder alcanzar la MX5 con ICS activo).
inet_setup() {
  IF="$1"
  ip addr add $IPINET/24 dev "$IF" 2>/dev/null
  if [ -e "$NOINET" ]; then log "noinet: IP $IPINET puesta, sin ruta ni DNS ($NOINET)"; return 0; fi
  ip route replace default via $GWINET dev "$IF" metric 900 2>/dev/null
  if command -v resolvectl >/dev/null 2>&1; then
    resolvectl dns "$IF" $DNSINET >/dev/null 2>&1
    resolvectl domain "$IF" '~.' >/dev/null 2>&1
  fi
  log "internet por PC: $IPINET/24 gw $GWINET dns $DNSINET en $IF"
  if [ -e "$DHCPF" ] && command -v udhcpc >/dev/null 2>&1; then
    [ -r "$DHCPPID" ] && kill "$(cat "$DHCPPID")" 2>/dev/null
    ( udhcpc -i "$IF" -p "$DHCPPID" -t 8 -T 3 -A 5 -s "$DHCPS" >/dev/null 2>&1 & )
    log "dhcp: cliente iniciado en $IF (se suma a la IP fija; ruta DHCP con metrica 100)"
  fi
  return 0
}

# Este equipo NO tiene el comando 'timeout' (v6 fallaba por eso). Equivalente con busybox:
run_to() {
  _s=$1; shift
  "$@" &
  _p=$!
  ( sleep "$_s"; kill "$_p" 2>/dev/null ) >/dev/null 2>&1 &
  _k=$!
  wait "$_p" 2>/dev/null
  _rc=$?
  kill "$_k" 2>/dev/null
  return $_rc
}

# 0100A8C0 (formato /proc/net) -> 192.168.0.1
hexip() {
  set -- $(echo "$1" | sed 's/\(..\)\(..\)\(..\)\(..\)/\4 \3 \2 \1/')
  printf "%d.%d.%d.%d" 0x$1 0x$2 0x$3 0x$4
}

# Lista conexiones TCP no locales con el proceso dueno (solo estados 01 establecida y 02 SYN enviado).
# $1 = "todas" para incluir tambien los demas estados.
conns() {
  MAP=""
  awk 'NR>1 && $4!="0A" && $3 !~ /^0100007F:/ {print $3,$4,$10}' /proc/net/tcp 2>/dev/null | while read r st ino; do
    case "$st" in 01|02) ;; *) [ "$1" = todas ] || continue ;; esac
    own="sin-dueno"
    if [ "$ino" != 0 ]; then
      [ -z "$MAP" ] && MAP=$(ls -l /proc/[0-9]*/fd/* 2>/dev/null | grep 'socket:\[')
      m=$(echo "$MAP" | grep "socket:\[$ino\]" | head -n1 | sed 's/.* \/proc\/\([0-9]*\)\/fd.*/\1/')
      [ -n "$m" ] && own="pid $m $(cat /proc/$m/comm 2>/dev/null)"
    fi
    echo "$(hexip ${r%:*}):$((0x${r#*:})) estado=$st $own"
  done
}

# Anota (una sola vez cada una) las conexiones nuevas; se llama desde el bucle del servicio.
connwatch() {
  [ -e "$G" ] || return 0
  out=$(conns)
  [ -z "$out" ] && return 0
  echo "$out" | while read line; do
    grep -qsF "$line" /tmp/mx5net.conn.seen 2>/dev/null && continue
    echo "$line" >> /tmp/mx5net.conn.seen
    tlog "conexion nueva: $line"
  done
  [ "$(wc -l < /tmp/mx5net.conn.seen 2>/dev/null || echo 0)" -gt 2000 ] && : > /tmp/mx5net.conn.seen
  return 0
}

# Prueba de conectividad. Escribe en $TESTLOG (sin interpretar: cada linea lleva el codigo de salida real).
nettest() {
  IF=$(gadget_netdev) || return 0
  [ "$(cat /sys/class/udc/$UDC_NAME/state 2>/dev/null)" = configured ] || return 0
  [ -e "$NOINET" ] && return 0
  tlog "== prueba v7 modo=$(cat $MODECUR 2>/dev/null) if=$IF fecha-utc=$(date -u '+%Y-%m-%d %H:%M:%S')"
  ping -c1 -W2 $GWINET >/dev/null 2>&1; tlog "ping pc $GWINET rc=$? (0=ok; Windows suele bloquear el ping)"
  ping -c1 -W3 1.1.1.1 >/dev/null 2>&1; tlog "ping 1.1.1.1 rc=$?"
  for h in account.headrushfx.com api.inmusicbrands.com dropbox.enginedj.com autoupdate.headrushfx.com api.tidal.com; do
    r=$(run_to 6 nslookup $h 2>&1); rc=$?
    ip=$(echo "$r" | grep '^Address' | grep -v '127.0.0' | head -n1 | tr -d '\t')
    tlog "dns $h rc=$rc ${ip:-sin-direccion}"
    ping -c1 -W3 $h >/dev/null 2>&1; tlog "ping por nombre $h rc=$?"
  done
  # Conexion TCP real al puerto 443 (distingue 'solo ICMP/DNS pasan' de 'TCP tambien pasa')
  for t in 1.1.1.1 account.headrushfx.com; do
    r=$(echo | run_to 6 telnet $t 443 2>&1); rc=$?
    case "$r" in *onnected*) tlog "tcp443 $t CONECTA (rc=$rc)";; *) tlog "tcp443 $t NO conecta (rc=$rc) $(echo "$r" | head -n1)";; esac
  done
  tlog "reloj: $(date -u '+%Y-%m-%d %H:%M:%S') utc; hwclock: $(hwclock -r 2>&1 | head -n1)"
  tlog "ruta: $(ip route 2>/dev/null | tr '\n' ';')"
  tlog "dns del sistema: $(resolvectl dns 2>/dev/null | tr '\n' ';')"
  tlog "sockets UDP a puerto 53 (DNS directo):"
  awk 'NR>1 && $3 ~ /:0035$/ {print $3,$10}' /proc/net/udp 2>/dev/null | while read r ino; do
    tlog "   udp dns $(hexip ${r%:*}) inodo=$ino"
  done
  tlog "conexiones TCP (todas) con proceso:"
  conns todas | while read line; do tlog "   $line"; done
  tlog "== fin"
  return 0
}
nettest_bg() {
  ( exec 7>/tmp/mx5net.test.lock; flock -n 7 || exit 0; nettest ) >/dev/null 2>&1 &
}

gadget_netdev() {
  for n in /sys/class/net/*; do
    grep -qs "DEVTYPE=gadget" "$n/uevent" 2>/dev/null && { basename "$n"; return 0; }
  done
  return 1
}

gadget_down() {
  [ -e "$G" ] || return 0
  echo "" > "$G/UDC" 2>/dev/null
  rm -f "$G/os_desc/c.1"
  rm -f "$G"/configs/c.1/*.usb0
  rmdir "$G/configs/c.1/strings/0x409" 2>/dev/null
  rmdir "$G/configs/c.1" 2>/dev/null
  rmdir "$G"/functions/*.usb0 2>/dev/null
  rmdir "$G/strings/0x409" 2>/dev/null
  rmdir "$G" 2>/dev/null
  rm -f "$MODECUR"
  [ -r "$DHCPPID" ] && { kill "$(cat "$DHCPPID")" 2>/dev/null; rm -f "$DHCPPID"; }
  log "gadget de red retirado"
}

gadget_up() {
  MODE=$(read_mode)
  HOSTMAC=$(pick_mac)
  FIXIP=$(pick_ip)
  modprobe libcomposite >/dev/null 2>&1
  mkdir "$G" 2>/dev/null || return 1
  (
    cd "$G" || exit 1
    echo 0x1209 > idVendor || exit 1
    case "$MODE" in
      rndis) echo 0x5E01 > idProduct || exit 1 ;;
      ecm)   echo 0x5E02 > idProduct || exit 1 ;;
      ncm)   echo 0x5E03 > idProduct || exit 1 ;;
    esac
    echo 0x0100 > bcdDevice
    echo 0xEF > bDeviceClass
    echo 0x02 > bDeviceSubClass
    echo 0x01 > bDeviceProtocol
    mkdir -p strings/0x409 || exit 1
    echo "HeadRush" > strings/0x409/manufacturer || exit 1
    echo "MX5 USB-Net" > strings/0x409/product || exit 1
    echo "mx5net0001" > strings/0x409/serialnumber
    mkdir -p configs/c.1/strings/0x409 || exit 1
    echo "$MODE" > configs/c.1/strings/0x409/configuration || exit 1
    echo 100 > configs/c.1/MaxPower
    mkdir functions/$MODE.usb0 || exit 1
    echo "$HOSTMAC" > functions/$MODE.usb0/host_addr
    echo "$MACDEV" > functions/$MODE.usb0/dev_addr
    if [ "$MODE" = rndis ]; then
      echo 1 > os_desc/use || exit 1
      echo 0xcd > os_desc/b_vendor_code || exit 1
      echo MSFT100 > os_desc/qw_sign || exit 1
      echo RNDIS > functions/rndis.usb0/os_desc/interface.rndis/compatible_id || exit 1
      echo 5162001 > functions/rndis.usb0/os_desc/interface.rndis/sub_compatible_id
    fi
    ln -s functions/$MODE.usb0 configs/c.1 || exit 1
    [ "$MODE" = rndis ] && { ln -s configs/c.1 os_desc || exit 1; }
    echo "$UDC_NAME" > UDC || exit 1
  )
  if [ $? -ne 0 ]; then
    log "fallo al crear el gadget de red (modo $MODE)"
    gadget_down
    return 1
  fi
  echo "$MODE" > "$MODECUR"
  IF=$(gadget_netdev)
  if [ -n "$IF" ]; then
    ip addr flush dev "$IF" 2>/dev/null
    ip addr add $IPADDR/24 dev "$IF" 2>/dev/null
    [ -n "$FIXIP" ] && ip addr add "$FIXIP" dev "$IF" 2>/dev/null
    ip link set "$IF" up 2>/dev/null
    cat /sys/class/net/$IF/statistics/rx_packets > "$RX0" 2>/dev/null
    AUTOT=0
    inet_setup "$IF"
    log "gadget de red activo (modo $MODE): $IF = $IPADDR/24${FIXIP:+ + $FIXIP} mac-host=$HOSTMAC (UDC $(cat /sys/class/udc/$UDC_NAME/state 2>/dev/null))"
  else
    log "gadget de red activo (modo $MODE) pero sin interfaz de red"
  fi
  return 0
}

case "$1" in
evil-begin)
  exec 9>"$LOCK"
  flock -w 10 9
  touch "$FLAG"
  gadget_down
  flock -u 9
  ;;
evil-end)
  exec 9>"$LOCK"
  flock -w 10 9
  rm -f "$FLAG"
  flock -u 9
  ;;
daemon)
  exec 8>/tmp/mx5net.daemon.lock
  flock -n 8 || exit 0
  log "daemon mx5net $VER iniciado"
  sleep 25
  idle=0; fails=0
  while :; do
    sleep 3
    exec 9>"$LOCK"
    flock 9
    if [ -e "$FLAG" ] || [ -e "$CFG/g1" ] || [ -e "$CFG/g2" ]; then
      idle=0
    elif [ -e "$G" ]; then
      # Cambio de modo en caliente: solo si el disco HeadRush esta montado (si no, no se puede leer el archivo)
      if want_auto; then auto_check; fi
      if mountpoint -q "$USBMNT" 2>/dev/null; then
        want=$(read_mode)
        cur=$(cat "$MODECUR" 2>/dev/null)
        if [ -n "$cur" ] && [ "$want" != "$cur" ]; then
          log "cambio de modo $cur -> $want"
          gadget_down
        fi
      fi
    else
      idle=$((idle + 1))
      if [ $idle -ge 2 ]; then
        if gadget_up; then fails=0; else fails=$((fails + 1)); fi
        idle=0
      fi
    fi
    flock -u 9
    TICKS=$((TICKS + 1))
    connwatch
    if [ $TICKS -ge 20 ]; then TICKS=0; [ -e "$G" ] && nettest_bg; fi
    if [ $fails -ge 3 ]; then log "demasiados fallos, pausa"; sleep 120; fails=0; fi
  done
  ;;
*)
  echo "Uso: $0 evil-begin [audio|storage] | evil-end | daemon" >&2
  exit 2
  ;;
esac
exit 0
