package main

import (
	"archive/tar"
	"bytes"
	"compress/gzip"
	"context"
	"crypto/rand"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync/atomic"
	"testing"
	"time"
)

// fakeDev: un "Bridge" simulado. Ejecuta de verdad los scripts SHELL con sh, contra un árbol de archivos falso.
type fakeDev struct {
	replies  chan []byte
	dropNext int32
	shells   int32
}

func newFake() *fakeDev { return &fakeDev{replies: make(chan []byte, 4096)} }

func (f *fakeDev) Send(p []byte) error {
	if len(p) < 5 {
		return nil
	}
	seq, cmd := p[3], p[4]
	text := unescapeWire(string(p[5:]))
	go f.handle(seq, cmd, text)
	return nil
}

func (f *fakeDev) Recv(t time.Duration) ([]byte, error) {
	select {
	case d := <-f.replies:
		return d, nil
	case <-time.After(t):
		return nil, errTimeout
	}
}
func (f *fakeDev) Drain() {
	for {
		select {
		case <-f.replies:
		default:
			return
		}
	}
}
func (f *fakeDev) Close() error { return nil }

func (f *fakeDev) handle(seq, cmd byte, text string) {
	if atomic.LoadInt32(&f.dropNext) > 0 && cmd&0x1f == 0x0B {
		atomic.AddInt32(&f.dropNext, -1)
		return
	}
	switch cmd & 0x1f {
	case 0x01:
		f.replies <- append([]byte{0x7D, 0x48, 0x52, seq, 0x01, 0, 1}, []byte("MX5Bridge-0.7 f_midi")...)
	case 0x0B:
		atomic.AddInt32(&f.shells, 1)
		c := exec.Command("sh", "-c", text)
		var out bytes.Buffer
		c.Stdout, c.Stderr = &out, &out
		rc := 0
		if err := c.Run(); err != nil {
			if ee, ok := err.(*exec.ExitError); ok {
				rc = ee.ExitCode()
			} else {
				rc = 127
			}
		}
		js, _ := json.Marshal(map[string]any{"ok": 1, "rows": []map[string]any{{"rc": rc, "out": out.String()}}})
		body := escapeWire(string(js))
		total := (len(body) + 379) / 380
		if total == 0 {
			total = 1
		}
		for i := 0; i < total; i++ {
			end := (i + 1) * 380
			if end > len(body) {
				end = len(body)
			}
			d := []byte{0x7D, 0x48, 0x52, seq, 0x0B, byte(i >> 7), byte(i & 0x7f), byte(total >> 7), byte(total & 0x7f)}
			d = append(d, []byte(body[i*380:end])...)
			f.replies <- d
		}
	}
}

func rnd(n int) []byte { b := make([]byte, n); rand.Read(b); return b }

func mustWrite(t *testing.T, p string, b []byte) {
	t.Helper()
	os.MkdirAll(filepath.Dir(p), 0o755)
	if err := os.WriteFile(p, b, 0o755); err != nil {
		t.Fatal(err)
	}
}

type fixture struct {
	root string
	env  Env
	dev  map[string][]byte
}

func makeFixture(t *testing.T) *fixture {
	root := t.TempDir()
	e := Env{Root: root, Proc: root + "/proc", Sys: root + "/sys", Dev: root + "/dev", Data: root + "/data", Sqlite: "/usr/Evil/Scripts/mx5bridge-sqlite3"}
	fx := &fixture{root: root, env: e, dev: map[string][]byte{}}
	mustWrite(t, root+"/usr/Evil/Evil", rnd(1<<20+12345))
	mustWrite(t, root+"/usr/Evil/Scripts/evil", []byte("#!/bin/sh\necho hi\n"))
	mustWrite(t, root+"/usr/Evil/lib/libx.so", rnd(300000))
	mustWrite(t, root+"/etc/systemd/system/evil.service", []byte("[Service]\nExecStart=/usr/Evil/Scripts/evil\n"))
	mustWrite(t, root+"/etc/os-release", []byte("NAME=test\nVERSION=2.7\n"))
	mustWrite(t, root+"/usr/Evil/Scripts/mx5bridge-sqlite3", []byte(`#!/bin/sh
exec python3 -c '
import sys, sqlite3
db, cmd = sys.argv[1], sys.argv[2]
con = sqlite3.connect(db)
if cmd.startswith(".backup"):
    dst = cmd.split("\x27")[1]
    out = sqlite3.connect(dst); con.backup(out); out.close()
else:
    for r in con.execute(cmd): print(r[0])
' "$@"
`))
	// datos
	os.MkdirAll(root+"/data", 0o755)
	if err := exec.Command("python3", "-c", `import sqlite3,sys
c=sqlite3.connect(sys.argv[1]); c.execute("create table rigs(id integer primary key, name text)")
c.executemany("insert into rigs(name) values (?)",[("rig%d"%i,) for i in range(500)]); c.commit()`, root+"/data/evil.db").Run(); err != nil {
		os.MkdirAll(root+"/data", 0o755)
		t.Skip("python3/sqlite3 no disponible")
	}
	mustWrite(t, root+"/data/NAM/modelo ñandú.nam", rnd(2<<20))
	mustWrite(t, root+"/data/mx5bridge/cfg.json", []byte(`{"a":1}`))
	mustWrite(t, root+"/data/usb_mnt/enorme.bin", rnd(3<<20)) // no debe entrar en el respaldo
	mustWrite(t, root+"/data/usb.img", rnd(3<<20))            // imagen del disco USB: tampoco
	// dispositivos
	mustWrite(t, root+"/dev/mmcblk0p5", rnd(6<<20))   // raíz
	mustWrite(t, root+"/dev/mmcblk0p2", rnd(1<<20))   // arranque
	mustWrite(t, root+"/dev/mmcblk0p3", rnd(512<<10)) // otra pequeña
	mustWrite(t, root+"/dev/mmcblk0p6", rnd(4<<20))   // datos (montada)
	mustWrite(t, root+"/dev/mmcblk0", rnd(10<<20))
	for _, n := range []string{"mmcblk0p5", "mmcblk0p2", "mmcblk0p3", "mmcblk0p6", "mmcblk0"} {
		b, _ := os.ReadFile(root + "/dev/" + n)
		fx.dev[n] = b
	}
	type pp struct {
		n, name string
		bytes   int
	}
	for _, p := range []pp{{"mmcblk0p2", "boot", 1 << 20}, {"mmcblk0p3", "misc", 512 << 10}, {"mmcblk0p5", "rootfs", 6 << 20}, {"mmcblk0p6", "az01-data", 4 << 20}} {
		d := root + "/sys/devices/mmcblk0/" + p.n
		os.MkdirAll(d, 0o755)
		os.WriteFile(d+"/partition", []byte("1\n"), 0o644)
		os.WriteFile(d+"/size", []byte(fmt.Sprintf("%d\n", p.bytes/512)), 0o644)
		os.WriteFile(d+"/uevent", []byte("MAJOR=179\nPARTNAME="+p.name+"\n"), 0o644)
		os.MkdirAll(root+"/sys/class/block", 0o755)
		os.Symlink(d, root+"/sys/class/block/"+p.n)
	}
	os.WriteFile(root+"/sys/devices/mmcblk0/size", []byte("20480\n"), 0o644)
	os.MkdirAll(root+"/sys/class/block", 0o755)
	os.Symlink(root+"/sys/devices/mmcblk0", root+"/sys/class/block/mmcblk0")
	mustWrite(t, root+"/proc/mounts", []byte(fmt.Sprintf("%s/dev/mmcblk0p5 / ext4 ro 0 0\n%s/dev/mmcblk0p6 /media/az01-internal ext4 rw 0 0\n", root, root)))
	mustWrite(t, root+"/proc/cmdline", []byte("console=ttyS2 root=/dev/mmcblk0p5 androidboot.serialno=ABC123SECRET rw\n"))
	mustWrite(t, root+"/proc/partitions", []byte("major minor #blocks name\n 179 5 6144 mmcblk0p5\n"))
	return fx
}

func newBridgeFor(t *testing.T, fd *fakeDev) *Bridge {
	br := NewBridge(fd)
	if _, err := br.Ping(); err != nil {
		t.Fatal(err)
	}
	if !br.atLeast(0, 6) {
		t.Fatal("version")
	}
	return br
}

func TestEscape(t *testing.T) {
	for _, s := range []string{"hola", "ñandú.nam", "日本語", "a\tb\nc", "emoji 😀 fin"} {
		if got := unescapeWire(escapeWire(s)); got != s {
			t.Fatalf("%q -> %q", s, got)
		}
	}
	if strings.ContainsAny(escapeWire("ñ"), "ñ") {
		t.Fatal("no escapó")
	}
}

func TestFullBackup(t *testing.T) {
	fx := makeFixture(t)
	fd := newFake()
	br := newBridgeFor(t, fd)
	rc, out, err := br.ShellRetry(fx.env.ScanScript(), 60*time.Second)
	if err != nil || rc != 0 {
		t.Fatalf("scan rc=%d err=%v out=%s", rc, err, out)
	}
	si := ParseScan(out)
	t.Logf("scan: %+v", si.Kv)
	if strings.Contains(out, "ABC123SECRET") || strings.Contains(strings.ToLower(si.Kv["cmdline"]), "serial") {
		t.Fatalf("el número de serie no debe aparecer: %q", si.Kv["cmdline"])
	}
	if si.RootPart != "mmcblk0p5" {
		t.Fatalf("rootdev=%q", si.RootPart)
	}
	parts, disk := si.SystemParts()
	if disk != "mmcblk0" || len(parts) != 3 {
		t.Fatalf("parts=%+v disk=%s", parts, disk)
	}
	for _, p := range parts {
		if p.Name == "mmcblk0p6" {
			t.Fatal("la partición de datos montada no debe entrar")
		}
	}
	outDir := t.TempDir() + "/resp"
	var logs []string
	r := &Runner{Br: br, Env: fx.env, Log: func(s string) { logs = append(logs, s) }, Prog: func(Progress) {}}
	atomic.StoreInt32(&fd.dropNext, 0)
	man, err := r.Run(context.Background(), si, Options{Engine: true, System: true, Data: true, OutDir: outDir})
	for _, l := range logs {
		t.Log(l)
	}
	if err != nil {
		t.Fatal(err)
	}
	if !man.Complete {
		t.Fatalf("incompleto: %+v", man.Items)
	}
	// motor: contiene Evil y el servicio
	names := tarNames(t, outDir+"/motor_evil_usr_Evil.tar.gz")
	for _, w := range []string{"usr/Evil/Evil", "usr/Evil/Scripts/evil", "etc/systemd/system/evil.service"} {
		if !contains(names, w) {
			t.Fatalf("falta %s en %v", w, names)
		}
	}
	// datos: sin usb_mnt ni evil.db, con NAM
	dn := tarNames(t, outDir+"/datos_Evil.tar.gz")
	for _, n := range dn {
		if strings.Contains(n, "usb_mnt") || n == "evil.db" || n == "usb.img" {
			t.Fatalf("no debía incluirse: %s", n)
		}
	}
	if !contains(dn, "NAM/modelo ñandú.nam") || !contains(dn, "mx5bridge/cfg.json") {
		t.Fatalf("faltan datos: %v", dn)
	}
	// evil.db consistente
	chk, _ := exec.Command("python3", "-c", "import sqlite3,sys;c=sqlite3.connect(sys.argv[1]);print(c.execute('pragma integrity_check').fetchone()[0],c.execute('select count(*) from rigs').fetchone()[0])", outDir+"/evil.db").Output()
	if strings.TrimSpace(string(chk)) != "ok 500" {
		t.Fatalf("evil.db: %q", chk)
	}
	// particiones: descomprimidas == originales
	check := func(file, dev string, head int) {
		b := gunzip(t, outDir+"/"+file)
		want := fx.dev[dev]
		if head > 0 {
			want = want[:head]
		}
		if !bytes.Equal(b, want) {
			t.Fatalf("%s no coincide con %s (%d vs %d bytes)", file, dev, len(b), len(want))
		}
	}
	check("sistema_mmcblk0p5_rootfs.img.gz", "mmcblk0p5", 0)
	check("sistema_mmcblk0p2_boot.img.gz", "mmcblk0p2", 0)
	check("sistema_mmcblk0p3_misc.img.gz", "mmcblk0p3", 0)
	check("disco_cabecera_8MiB.img.gz", "mmcblk0", 8<<20)
	// carpeta temporal borrada
	if _, err := os.Stat(fx.root + "/data/usb_mnt/.mx5bk_tmp"); err == nil {
		t.Fatal("quedó la carpeta temporal")
	}
	// verificación en PC
	ok, err := VerifyDir(outDir, func(s string) { t.Log("verify:", s) })
	if err != nil || !ok {
		t.Fatalf("verify ok=%v err=%v", ok, err)
	}
	// corromper un byte debe detectarse
	p := outDir + "/motor_evil_usr_Evil.tar.gz"
	b, _ := os.ReadFile(p)
	b[len(b)/2] ^= 0xFF
	os.WriteFile(p, b, 0o644)
	ok, _ = VerifyDir(outDir, func(string) {})
	if ok {
		t.Fatal("no detectó la corrupción")
	}
}

func TestRetryAfterDroppedReply(t *testing.T) {
	fx := makeFixture(t)
	fd := newFake()
	br := newBridgeFor(t, fd)
	_, out, err := br.ShellRetry(fx.env.ScanScript(), 60*time.Second)
	if err != nil {
		t.Fatal(err)
	}
	si := ParseScan(out)
	outDir := t.TempDir() + "/r"
	r := &Runner{Br: br, Env: fx.env, Log: func(string) {}, Prog: func(Progress) {}}
	atomic.StoreInt32(&fd.dropNext, 0)
	// pierde una respuesta en medio del trabajo
	go func() {
		time.Sleep(1500 * time.Millisecond)
		atomic.StoreInt32(&fd.dropNext, 1)
	}()
	man, err := r.Run(context.Background(), si, Options{Engine: true, OutDir: outDir})
	if err != nil || !man.Complete {
		t.Fatalf("err=%v man=%+v", err, man)
	}
}

func TestCancel(t *testing.T) {
	fx := makeFixture(t)
	fd := newFake()
	br := newBridgeFor(t, fd)
	_, out, _ := br.ShellRetry(fx.env.ScanScript(), 60*time.Second)
	si := ParseScan(out)
	ctx, cancel := context.WithCancel(context.Background())
	go func() { time.Sleep(1200 * time.Millisecond); cancel() }()
	r := &Runner{Br: br, Env: fx.env, Log: func(string) {}, Prog: func(Progress) {}}
	_, err := r.Run(ctx, si, Options{Engine: true, System: true, Data: true, OutDir: t.TempDir() + "/c"})
	if err != errCanceled {
		t.Fatalf("err=%v", err)
	}
	time.Sleep(500 * time.Millisecond)
	if _, err := os.Stat(fx.root + "/data/usb_mnt/.mx5bk_tmp"); err == nil {
		t.Fatal("quedó la carpeta temporal tras cancelar")
	}
}

func contains(l []string, s string) bool {
	for _, x := range l {
		if x == s {
			return true
		}
	}
	return false
}

func gunzip(t *testing.T, p string) []byte {
	f, err := os.Open(p)
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	z, err := gzip.NewReader(f)
	if err != nil {
		t.Fatal(err)
	}
	b, err := io.ReadAll(z)
	if err != nil {
		t.Fatal(err)
	}
	return b
}

func tarNames(t *testing.T, p string) []string {
	f, err := os.Open(p)
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	z, err := gzip.NewReader(f)
	if err != nil {
		t.Fatal(err)
	}
	tr := tar.NewReader(z)
	var out []string
	for {
		h, err := tr.Next()
		if err == io.EOF {
			return out
		}
		if err != nil {
			t.Fatal(err)
		}
		out = append(out, strings.TrimPrefix(h.Name, "./"))
	}
}

func TestShellReplyOkFormats(t *testing.T) {
	for _, c := range []struct {
		in string
		ok bool
	}{{`{"ok":1}`, true}, {`{"ok":0}`, false}, {`{"ok":true}`, true}, {`{"ok":false}`, false}, {`{"ok":"1"}`, true}, {`{}`, false}} {
		var r shellReply
		if err := json.Unmarshal([]byte(c.in), &r); err != nil {
			t.Fatalf("%s: %v", c.in, err)
		}
		if bool(r.Ok) != c.ok {
			t.Fatalf("%s: ok=%v", c.in, r.Ok)
		}
	}
}
