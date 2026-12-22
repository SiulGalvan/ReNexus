package main

import (
	"archive/tar"
	"compress/gzip"
	"context"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"time"
)

const (
	appVersion = "1.0.2"
	pageBytes  = 192 * 1024
)

type Options struct {
	Engine bool   `json:"engine"`
	System bool   `json:"system"`
	Data   bool   `json:"data"`
	OutDir string `json:"outdir"`
}

type Progress struct {
	Phase   string  `json:"phase"`
	Item    string  `json:"item"`
	Done    int64   `json:"done"`
	Total   int64   `json:"total"`
	Speed   float64 `json:"speed"`
	ETA     int     `json:"eta"`
	ItemIdx int     `json:"item_idx"`
	ItemCnt int     `json:"item_cnt"`
}

type ItemResult struct {
	Name     string `json:"name"`
	File     string `json:"file"`
	Desc     string `json:"desc"`
	Status   string `json:"status"` // ok | omitido | error
	Note     string `json:"note,omitempty"`
	Bytes    int64  `json:"bytes,omitempty"`
	RawBytes int64  `json:"raw_bytes,omitempty"`
	SHA256   string `json:"sha256,omitempty"`
}

type Manifest struct {
	Tool      string            `json:"tool"`
	Created   string            `json:"created"`
	Bridge    string            `json:"bridge"`
	Device    map[string]string `json:"device"`
	Partition []string          `json:"partitions"`
	Items     []ItemResult      `json:"items"`
	Complete  bool              `json:"complete"`
}

var safeName = regexp.MustCompile(`[^A-Za-z0-9_.-]+`)

func sanitize(s string) string { return strings.Trim(safeName.ReplaceAllString(s, "_"), "_") }

// BuildArtifacts arma la lista de cosas a respaldar según el escaneo y las casillas elegidas.
func BuildArtifacts(env Env, si ScanInfo, o Options) ([]Artifact, []string) {
	var arts []Artifact
	var warn []string
	if o.Engine {
		if si.Kv["evil_exists"] != "1" {
			warn = append(warn, "No se encontró /usr/Evil/Evil: el motor no se respalda.")
		} else {
			arts = append(arts, Artifact{Name: "engine", File: "motor_evil_usr_Evil.tar.gz",
				Desc:     "Motor Evil: /usr/Evil completo (binario, scripts, bibliotecas) y servicios evil*/mx5*",
				RawBytes: si.Int("engine_kb") * 1024, Producer: env.EngineProducer()})
		}
	}
	if o.Data {
		if si.Kv["data_exists"] != "1" {
			warn = append(warn, "No se encontró la carpeta de datos de Evil: los datos no se respaldan.")
		} else {
			arts = append(arts, Artifact{Name: "evildb", File: "evil.db",
				Desc: "Base de datos de rigs, setlists y bloques (copia consistente)", RawBytes: 0, Producer: env.DBProducer()})
			arts = append(arts, Artifact{Name: "datos", File: "datos_Evil.tar.gz",
				Desc:     "Resto de la carpeta de datos de Evil (sin evil.db ni el disco USB de la pedalera: usb.img y usb_mnt)",
				RawBytes: si.Int("data_kb") * 1024, Producer: env.DataProducer()})
		}
	}
	if o.System {
		parts, disk := si.SystemParts()
		if len(parts) == 0 || si.RootPart == "" {
			warn = append(warn, "No se pudo identificar la partición del sistema: no se respalda el sistema completo.")
		} else {
			if disk != "" {
				arts = append(arts, Artifact{Name: "disk_head", File: "disco_cabecera_8MiB.img.gz",
					Desc:     "Primeros 8 MiB del disco (tabla de particiones y cargador inicial)",
					RawBytes: 8 << 20, Producer: env.HeadProducer(disk, 8)})
			}
			for _, p := range parts {
				label := sanitize(p.PartName)
				fn := "sistema_" + p.Name
				if label != "" {
					fn += "_" + label
				}
				kind := "partición pequeña (arranque/kernel)"
				if p.Name == si.RootPart {
					kind = "partición raíz del sistema"
				}
				arts = append(arts, Artifact{Name: "sys_" + sanitize(p.Name), File: fn + ".img.gz",
					Desc: fmt.Sprintf("%s %s (%s)", kind, p.Name, p.PartName), RawBytes: p.Sectors * 512,
					Producer: env.PartProducer(p.Name)})
			}
		}
	}
	return arts, warn
}

type Runner struct {
	Br   *Bridge
	Env  Env
	Log  func(string)
	Prog func(Progress)
}

func (r *Runner) sh(ctx context.Context, script string, timeout time.Duration) (int, string, error) {
	if err := ctx.Err(); err != nil {
		return -1, "", errCanceled
	}
	return r.Br.ShellRetry(script, timeout)
}

var errCanceled = errors.New("cancelado por el usuario")

func kv(out string) map[string]string {
	m := map[string]string{}
	for _, ln := range strings.Split(out, "\n") {
		if i := strings.IndexByte(ln, '='); i > 0 {
			m[ln[:i]] = strings.TrimRight(ln[i+1:], "\r")
		}
	}
	return m
}

func fmtBytes(n int64) string {
	f := float64(n)
	switch {
	case n >= 1<<30:
		return fmt.Sprintf("%.2f GiB", f/(1<<30))
	case n >= 1<<20:
		return fmt.Sprintf("%.1f MiB", f/(1<<20))
	case n >= 1<<10:
		return fmt.Sprintf("%.0f KiB", f/(1<<10))
	}
	return fmt.Sprintf("%d B", n)
}

// Run hace el respaldo completo. Devuelve el manifiesto (también si quedó incompleto).
func (r *Runner) Run(ctx context.Context, si ScanInfo, o Options) (*Manifest, error) {
	arts, warns := BuildArtifacts(r.Env, si, o)
	for _, w := range warns {
		r.Log("AVISO: " + w)
	}
	if len(arts) == 0 {
		return nil, errors.New("no hay nada para respaldar con las opciones elegidas")
	}
	stg, freeKB := si.BestStaging()
	if stg == "" {
		return nil, errors.New("no se encontró una carpeta con permiso de escritura para el trabajo temporal en la pedalera")
	}
	if err := os.MkdirAll(o.OutDir, 0o755); err != nil {
		return nil, fmt.Errorf("no se pudo crear la carpeta de destino: %v", err)
	}
	man := &Manifest{Tool: "Respaldo Evil " + appVersion, Created: time.Now().Format(time.RFC3339), Bridge: r.Br.Version,
		Device: safeDevice(si), Partition: strings.Split(strings.Trim(si.Kv["partitions"], ";"), ";")}
	r.Log(fmt.Sprintf("Carpeta temporal en la pedalera: %s (libre: %s)", stg, fmtBytes(freeKB*1024)))
	if rc, out, err := r.sh(ctx, CleanupScript(stg), 30*time.Second); err != nil || rc != 0 {
		return nil, fmt.Errorf("no se pudo preparar la carpeta temporal: %v %s", err, out)
	}
	defer func() {
		r.Br.Shell(CleanupScript(stg), 30*time.Second)
	}()

	var doneAll int64
	complete := true
	for idx, a := range arts {
		if err := ctx.Err(); err != nil {
			return man, errCanceled
		}
		item := ItemResult{Name: a.Name, File: a.File, Desc: a.Desc, RawBytes: a.RawBytes}
		r.Log(fmt.Sprintf("[%d/%d] %s", idx+1, len(arts), a.Desc))
		if a.RawBytes > 0 && a.File != "evil.db" {
			need := (a.RawBytes*6/10 + 30<<20) / 1024
			if need > freeKB {
				item.Status, item.Note = "omitido", fmt.Sprintf("poco espacio libre en la pedalera (hacen falta ~%s, hay %s)", fmtBytes(need*1024), fmtBytes(freeKB*1024))
				r.Log("  OMITIDO: " + item.Note)
				man.Items = append(man.Items, item)
				complete = false
				continue
			}
		}
		n, sha, err := r.one(ctx, stg, a, o.OutDir, idx, len(arts))
		if err != nil {
			if err == errCanceled {
				return man, err
			}
			item.Status, item.Note = "error", err.Error()
			r.Log("  ERROR: " + err.Error())
			complete = false
		} else {
			item.Status, item.Bytes, item.SHA256 = "ok", n, sha
			r.Log(fmt.Sprintf("  OK: %s (%s), SHA-256 verificado", a.File, fmtBytes(n)))
			doneAll += n
		}
		man.Items = append(man.Items, item)
	}
	man.Complete = complete
	if err := writeReports(o.OutDir, man, si); err != nil {
		return man, err
	}
	return man, nil
}

// one: genera el archivo en la pedalera, lo baja a la PC y verifica el hash.
func (r *Runner) one(ctx context.Context, stg string, a Artifact, outDir string, idx, cnt int) (int64, string, error) {
	unit := fmt.Sprintf("mx5bk-%s-%d", sanitize(a.Name), time.Now().Unix())
	pr := Progress{Phase: "Preparando en la pedalera", Item: a.Desc, ItemIdx: idx + 1, ItemCnt: cnt}
	r.Prog(pr)
	if err := ctx.Err(); err != nil {
		return 0, "", errCanceled
	}
	rc, out, err := r.Br.Shell(r.Env.LaunchScript(stg, a, unit), 60*time.Second) // sin reintento: no se debe lanzar dos veces
	if err != nil {
		return 0, "", err
	}
	if rc != 0 {
		return 0, "", fmt.Errorf("no se pudo iniciar el trabajo en la pedalera (rc=%d): %s", rc, strings.TrimSpace(out))
	}
	// esperar
	start := time.Now()
	var size int64
	var devSha string
	for {
		select {
		case <-ctx.Done():
			return 0, "", errCanceled
		case <-time.After(2 * time.Second):
		}
		rc, out, err := r.sh(ctx, PollScript(stg, a.Name), 40*time.Second)
		if err != nil {
			return 0, "", err
		}
		if rc != 0 {
			return 0, "", fmt.Errorf("consulta de estado falló (rc=%d)", rc)
		}
		m := kv(out)
		tmp, _ := strconv.ParseInt(m["tmp"], 10, 64)
		pr.Phase = "Comprimiendo en la pedalera"
		pr.Done, pr.Total = tmp, 0
		r.Prog(pr)
		st := m["state"]
		if st == "done" {
			size, _ = strconv.ParseInt(strings.TrimSpace(m["size"]), 10, 64)
			devSha = strings.TrimSpace(m["sha"])
			if size <= 0 || len(devSha) != 64 {
				return 0, "", errors.New("el archivo preparado en la pedalera es inválido")
			}
			break
		}
		if strings.HasPrefix(st, "fail") {
			return 0, "", fmt.Errorf("falló en la pedalera (%s) %s", st, m["err"])
		}
		if time.Since(start) > 90*time.Minute {
			return 0, "", errors.New("tiempo agotado esperando a la pedalera")
		}
	}
	// descargar
	final := filepath.Join(outDir, a.File)
	part := final + ".part"
	f, err := os.Create(part)
	if err != nil {
		return 0, "", err
	}
	h := sha256.New()
	var got int64
	pages := int((size + pageBytes - 1) / pageBytes)
	t0 := time.Now()
	pr.Phase = "Descargando a la PC"
	pr.Total = size
	for k := 0; k < pages; k++ {
		var chunk []byte
		var lastErr error
		for try := 0; try < 4; try++ {
			if err := ctx.Err(); err != nil {
				f.Close()
				os.Remove(part)
				return 0, "", errCanceled
			}
			rc, b64, err := r.sh(ctx, PageScript(stg, a.Name, pageBytes, k), 90*time.Second)
			if err == nil && rc == 0 {
				chunk, err = base64.StdEncoding.DecodeString(strings.TrimSpace(b64))
				if err == nil {
					want := int64(pageBytes)
					if rem := size - int64(k)*pageBytes; rem < want {
						want = rem
					}
					if int64(len(chunk)) == want {
						lastErr = nil
						break
					}
					err = fmt.Errorf("página %d con %d bytes en vez de %d", k, len(chunk), want)
				}
			} else if err == nil {
				err = fmt.Errorf("lectura falló (rc=%d) %s", rc, strings.TrimSpace(b64))
			}
			lastErr = err
			chunk = nil
			time.Sleep(time.Second)
		}
		if lastErr != nil || chunk == nil {
			f.Close()
			os.Remove(part)
			return 0, "", fmt.Errorf("no se pudo leer la página %d de %d: %v", k+1, pages, lastErr)
		}
		if _, err := f.Write(chunk); err != nil {
			f.Close()
			return 0, "", err
		}
		h.Write(chunk)
		got += int64(len(chunk))
		pr.Done = got
		el := time.Since(t0).Seconds()
		if el > 0 {
			pr.Speed = float64(got) / el
			pr.ETA = int(float64(size-got) / pr.Speed)
		}
		r.Prog(pr)
	}
	if err := f.Close(); err != nil {
		return 0, "", err
	}
	pcSha := hex.EncodeToString(h.Sum(nil))
	if got != size || pcSha != devSha {
		os.Remove(part)
		return 0, "", fmt.Errorf("verificación falló: la copia en la PC (%s) no coincide con la de la pedalera (%s)", pcSha[:12], devSha[:12])
	}
	if err := os.Rename(part, final); err != nil {
		return 0, "", err
	}
	r.Br.Shell(CleanupFilesScript(stg, a.Name), 30*time.Second)
	return got, pcSha, nil
}

func safeDevice(si ScanInfo) map[string]string {
	keep := []string{"uname", "model", "cmdline", "evil_sha256", "evil_bytes", "os_release", "rootdev", "engine_kb", "data_kb"}
	m := map[string]string{}
	for _, k := range keep {
		if v, ok := si.Kv[k]; ok {
			m[k] = v
		}
	}
	return m
}

func writeReports(dir string, man *Manifest, si ScanInfo) error {
	b, _ := json.MarshalIndent(man, "", "  ")
	if err := os.WriteFile(filepath.Join(dir, "MANIFEST.json"), b, 0o644); err != nil {
		return err
	}
	var sums strings.Builder
	for _, it := range man.Items {
		if it.Status == "ok" {
			fmt.Fprintf(&sums, "%s  %s\n", it.SHA256, it.File)
		}
	}
	if err := os.WriteFile(filepath.Join(dir, "SHA256SUMS.txt"), []byte(sums.String()), 0o644); err != nil {
		return err
	}
	var info strings.Builder
	keys := make([]string, 0, len(man.Device))
	for k := range man.Device {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	for _, k := range keys {
		fmt.Fprintf(&info, "%s = %s\n", k, man.Device[k])
	}
	info.WriteString("\nParticiones:\n")
	for _, p := range si.Parts {
		fmt.Fprintf(&info, "  %s  sectores=%d  nombre=%s  montada_en=%s  disco=%s\n", p.Name, p.Sectors, p.PartName, p.Mount, p.Disk)
	}
	if err := os.WriteFile(filepath.Join(dir, "info_dispositivo.txt"), []byte(info.String()), 0o644); err != nil {
		return err
	}
	return os.WriteFile(filepath.Join(dir, "LEEME.txt"), []byte(leeme(man)), 0o644)
}

func leeme(man *Manifest) string {
	var sb strings.Builder
	sb.WriteString("RESPALDO DEL MOTOR EVIL (" + man.Tool + ")\r\n")
	sb.WriteString("Creado: " + man.Created + "\r\nBridge: " + man.Bridge + "\r\n\r\n")
	sb.WriteString("Contenido:\r\n")
	for _, it := range man.Items {
		sb.WriteString(fmt.Sprintf("  [%s] %s - %s", strings.ToUpper(it.Status), it.File, it.Desc))
		if it.Note != "" {
			sb.WriteString(" (" + it.Note + ")")
		}
		sb.WriteString("\r\n")
	}
	if !man.Complete {
		sb.WriteString("\r\nATENCION: el respaldo esta INCOMPLETO (hay elementos omitidos o con error).\r\n")
	}
	sb.WriteString(`
Para volver a la 2.7 despues de instalar la 5.2:
  1. Instalar de nuevo el firmware 2.7 original (Update.img) con el actualizador o el modo recuperacion.
     Esto repone el sistema y el motor Evil 2.7 de fabrica.
  2. Los datos (evil.db y datos_Evil.tar.gz) se pueden devolver despues, a mano o con ayuda.
  Los archivos .img.gz y el motor sirven como referencia exacta de lo que habia instalado,
  para rearmar un Update.img identico si hace falta.

Cada archivo se verifico con SHA-256 contra la copia de la pedalera (ver SHA256SUMS.txt).
Esta herramienta no escribe ni modifica nada del sistema de la pedalera: solo crea una carpeta
temporal (.mx5bk_tmp) junto a los datos y la borra al terminar.

Los datos pueden incluir licencias o activaciones de la cuenta del usuario: no los publiques.
`)
	return sb.String()
}

// VerifyDir comprueba un respaldo ya hecho (solo en la PC).
func VerifyDir(dir string, log func(string)) (bool, error) {
	b, err := os.ReadFile(filepath.Join(dir, "MANIFEST.json"))
	if err != nil {
		return false, errors.New("no se encontró MANIFEST.json en esa carpeta")
	}
	var man Manifest
	if err := json.Unmarshal(b, &man); err != nil {
		return false, fmt.Errorf("MANIFEST.json ilegible: %v", err)
	}
	all := true
	for _, it := range man.Items {
		if it.Status != "ok" {
			log(fmt.Sprintf("%s: no estaba en el respaldo (%s)", it.File, it.Status))
			all = false
			continue
		}
		p := filepath.Join(dir, it.File)
		f, err := os.Open(p)
		if err != nil {
			log("FALTA " + it.File)
			all = false
			continue
		}
		h := sha256.New()
		n, err := io.Copy(h, f)
		f.Close()
		if err != nil || hex.EncodeToString(h.Sum(nil)) != it.SHA256 || n != it.Bytes {
			log("CORRUPTO " + it.File)
			all = false
			continue
		}
		extra := ""
		if strings.HasSuffix(it.File, ".gz") {
			if e := testGzip(p, strings.HasSuffix(it.File, ".tar.gz")); e != nil {
				log("CORRUPTO (contenido) " + it.File + ": " + e.Error())
				all = false
				continue
			}
			extra = ", contenido íntegro"
		}
		log(fmt.Sprintf("OK %s (%s%s)", it.File, fmtBytes(n), extra))
	}
	if !man.Complete {
		log("NOTA: el respaldo se marcó como incompleto cuando se hizo.")
		all = false
	}
	return all, nil
}

func testGzip(path string, isTar bool) error {
	f, err := os.Open(path)
	if err != nil {
		return err
	}
	defer f.Close()
	zr, err := gzip.NewReader(f)
	if err != nil {
		return err
	}
	if !isTar {
		_, err = io.Copy(io.Discard, zr)
		return err
	}
	tr := tar.NewReader(zr)
	for {
		_, err := tr.Next()
		if err == io.EOF {
			return nil
		}
		if err != nil {
			return err
		}
	}
}
