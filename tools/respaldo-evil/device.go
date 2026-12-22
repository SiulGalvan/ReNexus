package main

// Scripts de shell que se ejecutan en la pedalera y el análisis de sus resultados.
// Todo es de SOLO LECTURA sobre el sistema de la pedalera, salvo la carpeta temporal de trabajo
// (.mx5bk_tmp) que se crea junto a los datos y se borra al terminar.

import (
	"fmt"
	"strconv"
	"strings"
)

// Env: rutas del dispositivo. En la pedalera son las reales; las pruebas las redirigen a una carpeta falsa.
type Env struct {
	Root   string // prefijo del sistema de archivos ("" en la pedalera)
	Proc   string
	Sys    string
	Dev    string
	Data   string // carpeta de datos de Evil
	Sqlite string // ruta (relativa a Root) de la shell sqlite del Bridge
}

func RealEnv() Env {
	return Env{Root: "", Proc: "/proc", Sys: "/sys", Dev: "/dev",
		Data: "/media/az01-internal/Evil", Sqlite: "/usr/Evil/Scripts/mx5bridge-sqlite3"}
}

func shq(s string) string { return "'" + strings.ReplaceAll(s, "'", `'\''`) + "'" }

func (e Env) header() string {
	return fmt.Sprintf("ROOT=%s; PROC=%s; SYS=%s; DEV=%s; DATA=%s; SQLITE=%s\n",
		shq(e.Root), shq(e.Proc), shq(e.Sys), shq(e.Dev), shq(e.Data), shq(e.Sqlite))
}

// ScanScript reúne información del equipo (sin números de serie) y tamaños estimados.
func (e Env) ScanScript() string {
	return e.header() + `
have() { command -v "$1" >/dev/null 2>&1 && echo 1 || echo 0; }
echo "uname=$(uname -a 2>&1)"
echo "model=$(tr -d '\000' < $PROC/device-tree/model 2>/dev/null)"
echo "cmdline=$(sed -e 's/ [^ ]*[Ss][Ee][Rr][Ii][Aa][Ll][^ ]*//g' -e 's/^[^ ]*[Ss][Ee][Rr][Ii][Aa][Ll][^ ]* *//' $PROC/cmdline 2>/dev/null)"
for t in gzip tar base64 sha256sum dd systemd-run setsid awk; do echo "tool_$t=$(have $t)"; done
[ -x "$ROOT$SQLITE" ] && echo "tool_sqlite=1" || echo "tool_sqlite=0"
echo "evil_active=$(systemctl is-active evil 2>/dev/null)"
[ -e "$ROOT/usr/Evil/Evil" ] && echo "evil_exists=1" || echo "evil_exists=0"
echo "evil_bytes=$(wc -c < "$ROOT/usr/Evil/Evil" 2>/dev/null)"
echo "evil_sha256=$(sha256sum "$ROOT/usr/Evil/Evil" 2>/dev/null | cut -d' ' -f1)"
echo "engine_kb=$(du -sk "$ROOT/usr/Evil" 2>/dev/null | cut -f1)"
echo "os_release=$(tr '\n' ';' < $ROOT/etc/os-release 2>/dev/null)"
[ -d "$DATA" ] && echo "data_exists=1" || echo "data_exists=0"
dkb=0
for f in "$DATA"/.[!.]* "$DATA"/..?* "$DATA"/*; do
  [ -e "$f" ] || continue
  case "$(basename "$f")" in usb_mnt|usb.img|.mx5bk_tmp) continue;; esac
  k=$(du -sk "$f" 2>/dev/null | cut -f1); dkb=$((dkb + ${k:-0}))
done
echo "data_kb=$dkb"
for c in "$DATA/usb_mnt" "$DATA"; do
  [ -d "$c" ] && [ -w "$c" ] || continue
  a=$(df -Pk "$c" 2>/dev/null | awk 'NR==2{print $4}')
  echo "stg=$c|${a:-0}"
done
rootdev=$(awk -v D="$DEV" '$2=="/" && index($1, D"/")==1 {d=$1} END{print d}' $PROC/mounts 2>/dev/null)
if [ "$rootdev" = "$DEV/root" ] || [ -z "$rootdev" ]; then
  set -- $(ls -l "$DEV/root" 2>/dev/null)
  mj=${5%,}; mn=$6
  if [ -n "$mn" ]; then rootdev="$DEV/$(basename "$(readlink -f "$SYS/dev/block/$mj:$mn")")"; fi
fi
echo "rootdev=$(basename "$rootdev" 2>/dev/null)"
for p in "$SYS"/class/block/*; do
  [ -f "$p/partition" ] || continue
  n=$(basename "$p")
  sz=$(cat "$p/size" 2>/dev/null)
  pn=$(sed -n 's/^PARTNAME=//p' "$p/uevent" 2>/dev/null | head -n1)
  mp=$(awk -v d="$DEV/$n" '$1==d{print $2; exit}' $PROC/mounts 2>/dev/null)
  dk=$(basename "$(readlink -f "$p/..")")
  echo "part=$n|${sz:-0}|$pn|$mp|$dk"
done
echo "partitions=$(tr '\n' ';' < $PROC/partitions 2>/dev/null)"
echo "SCAN_END=1"
`
}

// Artefacto a respaldar.
type Artifact struct {
	Name     string // identificador y base del nombre de archivo
	File     string // nombre en la PC
	Desc     string
	RawBytes int64  // tamaño sin comprimir (estimado)
	Producer string // fragmento de shell que escribe en "$STG/$N.tmp"
}

func (e Env) jobScript(stg string, a Artifact) string {
	return e.header() + fmt.Sprintf(`STG=%s; N=%s
rm -f "$STG/$N.done" "$STG/$N.fail" "$STG/$N.tmp" "$STG/$N.bin" "$STG/$N.err" "$STG/$N.rc"
fail() { echo "$1" > "$STG/$N.fail"; exit 1; }
%s
[ -s "$STG/$N.tmp" ] || fail "vacio"
mv "$STG/$N.tmp" "$STG/$N.bin" || fail "mv"
sha256sum "$STG/$N.bin" | cut -d' ' -f1 > "$STG/$N.sha" || fail "sha"
wc -c < "$STG/$N.bin" > "$STG/$N.size" || fail "size"
echo ok > "$STG/$N.done"
`, shq(stg), shq(a.Name), a.Producer)
}

// pipeline: ejecuta "$1" produciendo un flujo, lo comprime a $STG/$N.tmp y valida el código de salida del productor.
const gzPipe = `( ( %s ) 2>"$STG/$N.err"; echo $? > "$STG/$N.rc" ) | gzip -1 > "$STG/$N.tmp"
rc=$(cat "$STG/$N.rc" 2>/dev/null); [ -z "$rc" ] && rc=99
[ "$rc" -le 1 ] || fail "productor rc=$rc"
gzip -t "$STG/$N.tmp" || fail "gzip-t"`

func (e Env) EngineProducer() string {
	return fmt.Sprintf(`cd "$ROOT/" || fail "cd"
set --
for f in usr/Evil etc/systemd/system/evil* etc/systemd/system/mx5* lib/systemd/system/evil* lib/systemd/system/mx5* usr/lib/systemd/system/evil* usr/lib/systemd/system/mx5*; do
  [ -e "$f" ] && set -- "$@" "$f"
done
`+gzPipe, `tar -cf - "$@"`)
}

func (e Env) DataProducer() string {
	return fmt.Sprintf(`cd "$DATA" || fail "cd"
set --
for f in .[!.]* ..?* *; do
  [ -e "$f" ] || continue
  case "$f" in usb_mnt|usb.img|.mx5bk_tmp|evil.db|evil.db-wal|evil.db-shm) continue;; esac
  set -- "$@" "$f"
done
[ "$#" -gt 0 ] || fail "sin-datos"
`+gzPipe, `tar -cf - "$@"`)
}

// DBProducer: copia consistente de evil.db (sin parar a Evil).
func (e Env) DBProducer() string {
	return `[ -f "$DATA/evil.db" ] || fail "sin-evil.db"
ok=0
if [ -x "$ROOT$SQLITE" ]; then
  "$ROOT$SQLITE" "$DATA/evil.db" ".backup '$STG/$N.tmp'" >"$STG/$N.err" 2>&1 && ok=1
  if [ $ok = 1 ]; then
    chk=$("$ROOT$SQLITE" "$STG/$N.tmp" "pragma integrity_check" 2>/dev/null | head -n1)
    [ "$chk" = ok ] || ok=0
  fi
fi
if [ $ok = 0 ]; then rm -f "$STG/$N.tmp"; cp "$DATA/evil.db" "$STG/$N.tmp" || fail "cp"; echo "copia-simple" > "$STG/$N.err"; fi`
}

func (e Env) PartProducer(part string) string {
	return fmt.Sprintf(`[ -b "$DEV/%[1]s" ] || [ -f "$DEV/%[1]s" ] || fail "sin-dispositivo"
`+gzPipe, part, `dd if="$DEV/`+part+`" bs=1048576 2>/dev/null`)
}

func (e Env) HeadProducer(disk string, mib int) string {
	return fmt.Sprintf(`[ -b "$DEV/%[1]s" ] || [ -f "$DEV/%[1]s" ] || fail "sin-dispositivo"
`+gzPipe, disk, fmt.Sprintf(`dd if="$DEV/%s" bs=1048576 count=%d 2>/dev/null`, disk, mib))
}

// LaunchScript guarda el script de trabajo y lo arranca separado del Bridge (systemd-run si existe).
func (e Env) LaunchScript(stg string, a Artifact, unit string) string {
	body := e.jobScript(stg, a)
	return e.header() + fmt.Sprintf(`STG=%s; N=%s
mkdir -p "$STG" || exit 11
cat > "$STG/$N.job.sh" <<'MX5BK_EOF'
%s
MX5BK_EOF
chmod +x "$STG/$N.job.sh"
if command -v systemd-run >/dev/null 2>&1 && systemd-run --no-block --quiet --unit=%s /bin/sh "$STG/$N.job.sh" >/dev/null 2>&1; then
  echo started=systemd
elif command -v setsid >/dev/null 2>&1; then
  setsid /bin/sh "$STG/$N.job.sh" >/dev/null 2>&1 </dev/null &
  echo started=setsid
else
  nohup /bin/sh "$STG/$N.job.sh" >/dev/null 2>&1 </dev/null &
  echo started=nohup
fi
`, shq(stg), shq(a.Name), body, unit)
}

func PollScript(stg, name string) string {
	return fmt.Sprintf(`STG=%s; N=%s
if [ -f "$STG/$N.done" ]; then echo state=done; elif [ -f "$STG/$N.fail" ]; then echo "state=fail:$(cat "$STG/$N.fail")"; else echo state=run; fi
echo "tmp=$(wc -c < "$STG/$N.tmp" 2>/dev/null)"
echo "sha=$(cat "$STG/$N.sha" 2>/dev/null)"
echo "size=$(cat "$STG/$N.size" 2>/dev/null)"
echo "err=$(head -c 300 "$STG/$N.err" 2>/dev/null | tr '\n' ' ')"
echo "free=$(df -Pk "$STG" 2>/dev/null | awk 'NR==2{print $4}')"
`, shq(stg), shq(name))
}

func PageScript(stg, name string, page, k int) string {
	return fmt.Sprintf(`dd if=%s bs=%d skip=%d count=1 2>/dev/null | base64 -w 0`, shq(stg+"/"+name+".bin"), page, k)
}

func CleanupScript(stg string) string {
	return fmt.Sprintf(`systemctl stop 'mx5bk-*' >/dev/null 2>&1; rm -rf %s; echo cleaned`, shq(stg))
}

func CleanupFilesScript(stg, name string) string {
	return fmt.Sprintf(`rm -f %[1]s/%[2]s.job.sh %[1]s/%[2]s.done %[1]s/%[2]s.fail %[1]s/%[2]s.tmp %[1]s/%[2]s.bin %[1]s/%[2]s.err %[1]s/%[2]s.rc %[1]s/%[2]s.sha %[1]s/%[2]s.size; echo ok`, shq(stg), name)
}

// ---- análisis del escaneo ----

type Part struct {
	Name     string
	Sectors  int64
	PartName string
	Mount    string
	Disk     string
}

type ScanInfo struct {
	Kv    map[string]string
	Parts []Part
	Stgs  []struct {
		Dir    string
		FreeKB int64
	}
	RootPart string
}

func ParseScan(out string) ScanInfo {
	si := ScanInfo{Kv: map[string]string{}}
	for _, ln := range strings.Split(out, "\n") {
		ln = strings.TrimRight(ln, "\r")
		i := strings.IndexByte(ln, '=')
		if i <= 0 {
			continue
		}
		k, v := ln[:i], ln[i+1:]
		switch k {
		case "part":
			f := strings.Split(v, "|")
			if len(f) >= 5 {
				sz, _ := strconv.ParseInt(strings.TrimSpace(f[1]), 10, 64)
				si.Parts = append(si.Parts, Part{Name: f[0], Sectors: sz, PartName: f[2], Mount: f[3], Disk: f[4]})
			}
		case "stg":
			f := strings.Split(v, "|")
			if len(f) == 2 {
				kb, _ := strconv.ParseInt(strings.TrimSpace(f[1]), 10, 64)
				si.Stgs = append(si.Stgs, struct {
					Dir    string
					FreeKB int64
				}{f[0], kb})
			}
		default:
			si.Kv[k] = v
		}
	}
	si.RootPart = si.Kv["rootdev"]
	return si
}

func (s ScanInfo) Int(k string) int64 {
	v, _ := strconv.ParseInt(strings.TrimSpace(s.Kv[k]), 10, 64)
	return v
}

// BestStaging: la carpeta de trabajo con más espacio libre.
func (s ScanInfo) BestStaging() (string, int64) {
	best, free := "", int64(-1)
	for _, c := range s.Stgs {
		if c.FreeKB > free {
			best, free = c.Dir, c.FreeKB
		}
	}
	if best == "" {
		return "", 0
	}
	return best + "/.mx5bk_tmp", free
}

// SystemParts: la partición raíz y las particiones pequeñas sin montar (arranque, kernel...).
func (s ScanInfo) SystemParts() (parts []Part, disk string) {
	for _, p := range s.Parts {
		if p.Name == s.RootPart {
			disk = p.Disk
			break
		}
	}
	for _, p := range s.Parts {
		if p.Name == s.RootPart {
			parts = append(parts, p)
			continue
		}
		if p.Mount == "" && p.Sectors > 0 && p.Sectors <= 262144 && (disk == "" || p.Disk == disk) {
			parts = append(parts, p)
		}
	}
	return
}
