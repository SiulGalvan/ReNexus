package main

import (
	"context"
	"crypto/rand"
	_ "embed"
	"encoding/hex"
	"encoding/json"
	"flag"
	"fmt"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"sync"
	"time"
)

//go:embed ui.html
var uiHTML string

type App struct {
	mu      sync.Mutex
	token   string
	br      *Bridge
	env     Env
	scan    *ScanInfo
	running bool
	kind    string
	cancel  context.CancelFunc
	log     []string
	prog    Progress
	result  *jobResult
	logFile *os.File
}

type jobResult struct {
	Kind     string       `json:"kind"`
	OK       bool         `json:"ok"`
	Complete bool         `json:"complete"`
	Error    string       `json:"error,omitempty"`
	Dir      string       `json:"dir,omitempty"`
	Items    []ItemResult `json:"items,omitempty"`
}

func (a *App) addLog(s string) {
	line := time.Now().Format("15:04:05") + "  " + s
	a.mu.Lock()
	a.log = append(a.log, line)
	if a.logFile != nil {
		fmt.Fprintln(a.logFile, line)
	}
	a.mu.Unlock()
}

func jsonOut(w http.ResponseWriter, v any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, msg string) { jsonOut(w, map[string]any{"ok": false, "error": msg}) }

func defaultOutDir() string {
	ts := time.Now().Format("2006-01-02_1504")
	if home, err := os.UserHomeDir(); err == nil {
		return filepath.Join(home, "Documents", "RespaldoEvil", "Respaldo_"+ts)
	}
	return filepath.Join(".", "Respaldo_"+ts)
}

func (a *App) auth(h http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("X-Token") != a.token {
			http.Error(w, "no autorizado", 403)
			return
		}
		h(w, r)
	}
}

func (a *App) handlers() *http.ServeMux {
	mux := http.NewServeMux()
	mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/" || r.URL.Query().Get("t") != a.token {
			http.Error(w, "no autorizado", 403)
			return
		}
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		fmt.Fprint(w, uiHTML)
	})
	mux.HandleFunc("/api/ports", a.auth(func(w http.ResponseWriter, r *http.Request) {
		ins, outs, err := ListPorts()
		if err != nil {
			fail(w, err.Error())
			return
		}
		i, o, ok := AutoPick(ins, outs)
		jsonOut(w, map[string]any{"ok": true, "ins": ins, "outs": outs, "auto_in": i, "auto_out": o, "auto": ok, "outdir": defaultOutDir()})
	}))
	mux.HandleFunc("/api/connect", a.auth(func(w http.ResponseWriter, r *http.Request) {
		var req struct{ In, Out string }
		json.NewDecoder(r.Body).Decode(&req)
		a.mu.Lock()
		if a.running {
			a.mu.Unlock()
			fail(w, "hay un trabajo en curso")
			return
		}
		if a.br != nil {
			a.br.Close()
			a.br = nil
		}
		a.mu.Unlock()
		t, err := OpenPorts(req.In, req.Out)
		if err != nil {
			fail(w, err.Error())
			return
		}
		br := NewBridge(t)
		ver, err := br.Ping()
		if err != nil {
			br.Close()
			fail(w, "La pedalera no contestó al ping del Bridge ("+err.Error()+"). Revisá que esté encendida, con USB Audio apagado, y que tenga el firmware con Bridge.")
			return
		}
		if !br.atLeast(0, 6) {
			br.Close()
			fail(w, "El Bridge de la pedalera es "+ver+": hace falta 0.6 o superior para copiar archivos.")
			return
		}
		a.mu.Lock()
		a.br = br
		a.scan = nil
		a.mu.Unlock()
		a.addLog("Conectado: " + ver)
		jsonOut(w, map[string]any{"ok": true, "version": ver})
	}))
	mux.HandleFunc("/api/disconnect", a.auth(func(w http.ResponseWriter, r *http.Request) {
		a.mu.Lock()
		if a.br != nil && !a.running {
			a.br.Close()
			a.br = nil
			a.scan = nil
		}
		a.mu.Unlock()
		jsonOut(w, map[string]any{"ok": true})
	}))
	mux.HandleFunc("/api/scan", a.auth(func(w http.ResponseWriter, r *http.Request) {
		a.mu.Lock()
		br, run := a.br, a.running
		a.mu.Unlock()
		if br == nil {
			fail(w, "no hay conexión con la pedalera")
			return
		}
		if run {
			fail(w, "hay un trabajo en curso")
			return
		}
		a.addLog("Revisando la pedalera...")
		rc, out, err := br.ShellRetry(a.env.ScanScript(), 120*time.Second)
		if err != nil {
			fail(w, err.Error())
			return
		}
		if rc != 0 && !strings.Contains(out, "SCAN_END=1") {
			fail(w, fmt.Sprintf("la revisión falló (rc=%d): %s", rc, strings.TrimSpace(out)))
			return
		}
		si := ParseScan(out)
		a.mu.Lock()
		a.scan = &si
		a.mu.Unlock()
		arts, warns := BuildArtifacts(a.env, si, Options{Engine: true, System: true, Data: true})
		stg, free := si.BestStaging()
		type est struct {
			Group string `json:"group"`
			Desc  string `json:"desc"`
			Raw   int64  `json:"raw"`
		}
		var ests []est
		for _, x := range arts {
			g := "data"
			switch {
			case x.Name == "engine":
				g = "engine"
			case strings.HasPrefix(x.Name, "sys_") || x.Name == "disk_head":
				g = "system"
			}
			ests = append(ests, est{g, x.Desc, x.RawBytes})
		}
		jsonOut(w, map[string]any{"ok": true, "info": safeDevice(si), "evil_active": si.Kv["evil_active"],
			"items": ests, "warnings": warns, "staging": stg, "free_kb": free,
			"tools": map[string]string{"gzip": si.Kv["tool_gzip"], "tar": si.Kv["tool_tar"], "base64": si.Kv["tool_base64"], "sha256sum": si.Kv["tool_sha256sum"]}})
	}))
	mux.HandleFunc("/api/backup", a.auth(func(w http.ResponseWriter, r *http.Request) {
		var o Options
		json.NewDecoder(r.Body).Decode(&o)
		a.mu.Lock()
		if a.running || a.br == nil || a.scan == nil {
			a.mu.Unlock()
			fail(w, "primero conectá y revisá la pedalera, y esperá a que termine cualquier trabajo")
			return
		}
		if !o.Engine && !o.System && !o.Data {
			a.mu.Unlock()
			fail(w, "elegí al menos una opción")
			return
		}
		if strings.TrimSpace(o.OutDir) == "" {
			o.OutDir = defaultOutDir()
		}
		ctx, cancel := context.WithCancel(context.Background())
		a.running, a.kind, a.cancel, a.result, a.prog = true, "backup", cancel, nil, Progress{}
		br, si := a.br, *a.scan
		a.mu.Unlock()
		go func() {
			run := &Runner{Br: br, Env: a.env, Log: a.addLog, Prog: func(p Progress) { a.mu.Lock(); a.prog = p; a.mu.Unlock() }}
			man, err := run.Run(ctx, si, o)
			res := &jobResult{Kind: "backup", Dir: o.OutDir}
			if man != nil {
				res.Items, res.Complete = man.Items, man.Complete
			}
			if err != nil {
				res.Error = err.Error()
				a.addLog("TERMINÓ CON ERROR: " + err.Error())
			} else {
				res.OK = res.Complete
				a.addLog(fmt.Sprintf("Listo. Respaldo en %s (completo: %v)", o.OutDir, res.Complete))
			}
			a.mu.Lock()
			a.running, a.result, a.cancel = false, res, nil
			a.mu.Unlock()
			cancel()
		}()
		jsonOut(w, map[string]any{"ok": true, "outdir": o.OutDir})
	}))
	mux.HandleFunc("/api/verify", a.auth(func(w http.ResponseWriter, r *http.Request) {
		var req struct{ Dir string }
		json.NewDecoder(r.Body).Decode(&req)
		a.mu.Lock()
		if a.running {
			a.mu.Unlock()
			fail(w, "hay un trabajo en curso")
			return
		}
		a.running, a.kind, a.result, a.prog = true, "verify", nil, Progress{Phase: "Verificando"}
		a.mu.Unlock()
		go func() {
			a.addLog("Verificando " + req.Dir)
			ok, err := VerifyDir(req.Dir, a.addLog)
			res := &jobResult{Kind: "verify", OK: ok, Complete: ok, Dir: req.Dir}
			if err != nil {
				res.Error = err.Error()
				a.addLog("ERROR: " + err.Error())
			} else if ok {
				a.addLog("Verificación correcta: todos los archivos coinciden.")
			} else {
				a.addLog("Verificación con problemas (ver arriba).")
			}
			a.mu.Lock()
			a.running, a.result = false, res
			a.mu.Unlock()
		}()
		jsonOut(w, map[string]any{"ok": true})
	}))
	mux.HandleFunc("/api/cancel", a.auth(func(w http.ResponseWriter, r *http.Request) {
		a.mu.Lock()
		if a.cancel != nil {
			a.cancel()
		}
		a.mu.Unlock()
		a.addLog("Cancelando...")
		jsonOut(w, map[string]any{"ok": true})
	}))
	mux.HandleFunc("/api/status", a.auth(func(w http.ResponseWriter, r *http.Request) {
		since := 0
		fmt.Sscanf(r.URL.Query().Get("since"), "%d", &since)
		a.mu.Lock()
		defer a.mu.Unlock()
		if since > len(a.log) {
			since = 0
		}
		jsonOut(w, map[string]any{"ok": true, "running": a.running, "kind": a.kind, "connected": a.br != nil, "scanned": a.scan != nil,
			"version": func() string {
				if a.br != nil {
					return a.br.Version
				}
				return ""
			}(),
			"log": a.log[since:], "next": len(a.log), "prog": a.prog, "result": a.result})
	}))
	mux.HandleFunc("/api/open", a.auth(func(w http.ResponseWriter, r *http.Request) {
		var req struct{ Dir string }
		json.NewDecoder(r.Body).Decode(&req)
		if runtime.GOOS == "windows" && req.Dir != "" {
			exec.Command("explorer", filepath.Clean(req.Dir)).Start()
		}
		jsonOut(w, map[string]any{"ok": true})
	}))
	return mux
}

func openBrowser(url string) {
	switch runtime.GOOS {
	case "windows":
		exec.Command("rundll32", "url.dll,FileProtocolHandler", url).Start()
	case "darwin":
		exec.Command("open", url).Start()
	default:
		exec.Command("xdg-open", url).Start()
	}
}

func main() {
	port := flag.Int("port", 0, "puerto local (0 = automático)")
	nobrowser := flag.Bool("nobrowser", false, "no abrir el navegador")
	flag.Parse()
	tok := make([]byte, 16)
	rand.Read(tok)
	app := &App{token: hex.EncodeToString(tok), env: RealEnv()}
	if exe, err := os.Executable(); err == nil {
		if f, err := os.OpenFile(filepath.Join(filepath.Dir(exe), "respaldo_evil_log.txt"), os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0o644); err == nil {
			app.logFile = f
			defer f.Close()
		}
	}
	ln, err := net.Listen("tcp", fmt.Sprintf("127.0.0.1:%d", *port))
	if err != nil {
		fmt.Println("No se pudo abrir el puerto local:", err)
		os.Exit(1)
	}
	url := fmt.Sprintf("http://%s/?t=%s", ln.Addr().String(), app.token)
	app.addLog("Respaldo del motor Evil " + appVersion + " iniciado")
	fmt.Println("Respaldo del motor Evil", appVersion)
	fmt.Println("Abrí esta dirección en el navegador si no se abre sola:")
	fmt.Println(url)
	if !*nobrowser {
		openBrowser(url)
	}
	srv := &http.Server{Handler: app.handlers()}
	if err := srv.Serve(ln); err != nil {
		fmt.Println(err)
	}
}
