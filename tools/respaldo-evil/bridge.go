package main

// Cliente del Bridge de la pedalera (SysEx por USB-MIDI). Protocolo: docs/PROTOCOL.md de MX-Edit
// (MIT, TicT4x). Solo se usan PING (0x01) y SHELL (0x0B, Bridge >= 0.6, respuesta con cabecera larga).

import (
	"encoding/json"
	"errors"
	"fmt"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
	"unicode/utf16"
)

// Transport lleva mensajes SysEx completos. Los bytes van SIN F0 ni F7.
type Transport interface {
	Send(payload []byte) error
	Recv(timeout time.Duration) ([]byte, error) // errTimeout si no llega nada a tiempo
	Drain()
	Close() error
}

var errTimeout = errors.New("sin respuesta")

type Bridge struct {
	mu      sync.Mutex
	t       Transport
	seq     int
	Version string
	Major   int
	Minor   int
}

var hdr = []byte{0x7D, 0x48, 0x52}

func NewBridge(t Transport) *Bridge { return &Bridge{t: t} }

func (b *Bridge) Close() { b.t.Close() }

var reVer = regexp.MustCompile(`MX5Bridge-(\d+)\.(\d+)`)

func (b *Bridge) atLeast(maj, min int) bool {
	return b.Major > maj || (b.Major == maj && b.Minor >= min)
}

// Ping devuelve el texto de versión, p. ej. "MX5Bridge-0.7 f_midi".
func (b *Bridge) Ping() (string, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	body, _, err := b.request(0x01, "", 3*time.Second, false)
	if err != nil {
		return "", err
	}
	b.Version = body
	if m := reVer.FindStringSubmatch(body); m != nil {
		b.Major, _ = strconv.Atoi(m[1])
		b.Minor, _ = strconv.Atoi(m[2])
	}
	return body, nil
}

// request implementa el transporte de bridge.py: seq 1..127 repetido en cada parte de la respuesta.
func (b *Bridge) request(cmd byte, text string, timeout time.Duration, long bool) (string, byte, error) {
	b.seq = b.seq%127 + 1
	seq := byte(b.seq)
	c := cmd
	if long {
		c |= 0x20
	}
	data := append([]byte{}, hdr...)
	data = append(data, seq, c)
	esc := text
	if b.atLeast(0, 5) {
		esc = escapeWire(text)
	}
	for _, r := range esc {
		data = append(data, byte(r)&0x7F)
	}
	b.t.Drain()
	if err := b.t.Send(data); err != nil {
		return "", 0, err
	}
	parts := map[int]string{}
	total := -1
	deadline := time.Now().Add(timeout)
	for time.Now().Before(deadline) {
		d, err := b.t.Recv(50 * time.Millisecond)
		if err != nil {
			if err == errTimeout {
				continue
			}
			return "", 0, err
		}
		if len(d) < 5 || d[0] != hdr[0] || d[1] != hdr[1] || d[2] != hdr[2] || d[3] != seq {
			continue
		}
		code := d[4]
		var body string
		switch {
		case long && len(d) >= 9:
			total = int(d[7])<<7 | int(d[8])
			parts[int(d[5])<<7|int(d[6])] = string(d[9:])
			deadline = time.Now().Add(timeout)
			if len(parts) < total {
				continue
			}
			body = joinParts(parts, total)
		case !long && len(d) >= 7 && d[5] == 0 && d[6] >= 1 && d[5] < d[6]:
			total = int(d[6])
			parts[int(d[5])] = string(d[7:])
			deadline = time.Now().Add(timeout)
			if len(parts) < total {
				continue
			}
			body = joinParts(parts, total)
		default:
			body = string(d[5:])
		}
		if b.atLeast(0, 5) {
			body = unescapeWire(body)
		}
		if code == 0x7F {
			return "", code, errors.New("el Bridge respondió con error: " + body)
		}
		return body, code, nil
	}
	if len(parts) > 0 {
		return "", 0, fmt.Errorf("respuesta incompleta (%d de %d partes)", len(parts), total)
	}
	return "", 0, errTimeout
}

func joinParts(parts map[int]string, total int) string {
	var sb strings.Builder
	for i := 0; i < total; i++ {
		sb.WriteString(parts[i])
	}
	return sb.String()
}

// flexBool acepta true/false, 0/1 (número) y "0"/"1"/"true"/"false": el Bridge real manda `ok` como número.
type flexBool bool

func (f *flexBool) UnmarshalJSON(d []byte) error {
	s := strings.Trim(strings.TrimSpace(string(d)), `"`)
	switch strings.ToLower(s) {
	case "true", "1":
		*f = true
	case "false", "0", "null", "":
		*f = false
	default:
		n, err := strconv.ParseFloat(s, 64)
		if err != nil {
			return fmt.Errorf("valor booleano no reconocido: %s", s)
		}
		*f = n != 0
	}
	return nil
}

type shellReply struct {
	Ok   flexBool `json:"ok"`
	Err  string   `json:"err"`
	Rows []struct {
		Rc  json.Number `json:"rc"`
		Out string      `json:"out"`
	} `json:"rows"`
}

// Shell ejecuta un script como root en la pedalera: código de salida y salida (stdout+stderr).
func (b *Bridge) Shell(script string, timeout time.Duration) (int, string, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	if !b.atLeast(0, 6) {
		return -1, "", fmt.Errorf("hace falta el Bridge 0.6 o superior (instalado: %q)", b.Version)
	}
	body, _, err := b.request(0x0B, script, timeout, true)
	if err != nil {
		return -1, "", err
	}
	var r shellReply
	if err := json.Unmarshal([]byte(body), &r); err != nil {
		return -1, "", fmt.Errorf("respuesta ilegible del Bridge: %v", err)
	}
	if !bool(r.Ok) {
		return -1, "", errors.New("el Bridge rechazó el comando: " + r.Err)
	}
	if len(r.Rows) == 0 {
		return -1, "", errors.New("el Bridge no devolvió resultado")
	}
	rc, _ := r.Rows[0].Rc.Int64()
	return int(rc), r.Rows[0].Out, nil
}

// ShellRetry repite una vez si la respuesta no llegó o llegó incompleta (comandos de solo lectura).
func (b *Bridge) ShellRetry(script string, timeout time.Duration) (int, string, error) {
	rc, out, err := b.Shell(script, timeout)
	if err != nil && (err == errTimeout || strings.Contains(err.Error(), "incompleta")) {
		time.Sleep(500 * time.Millisecond)
		if _, perr := b.Ping(); perr != nil {
			return -1, "", fmt.Errorf("la pedalera dejó de responder: %v", err)
		}
		return b.Shell(script, timeout)
	}
	return rc, out, err
}

var reEsc = regexp.MustCompile("\x7f([0-9A-Fa-f]{4})")

// escapeWire: todo lo que no sea TAB, LF o 0x20..0x7E viaja como 0x7F + 4 hex (unidad UTF-16).
func escapeWire(s string) string {
	ok := true
	for _, r := range s {
		if !(r == '\t' || r == '\n' || (r >= 0x20 && r <= 0x7E)) {
			ok = false
			break
		}
	}
	if ok {
		return s
	}
	var sb strings.Builder
	for _, r := range s {
		if r == '\t' || r == '\n' || (r >= 0x20 && r <= 0x7E) {
			sb.WriteRune(r)
			continue
		}
		for _, u := range utf16.Encode([]rune{r}) {
			fmt.Fprintf(&sb, "\x7f%04X", u)
		}
	}
	return sb.String()
}

func unescapeWire(s string) string {
	if !strings.Contains(s, "\x7f") {
		return s
	}
	var units []uint16
	var sb strings.Builder
	flush := func() {
		if len(units) > 0 {
			sb.WriteString(string(utf16.Decode(units)))
			units = units[:0]
		}
	}
	for i := 0; i < len(s); {
		if s[i] == 0x7f && i+5 <= len(s) {
			if v, err := strconv.ParseUint(s[i+1:i+5], 16, 16); err == nil {
				units = append(units, uint16(v))
				i += 5
				continue
			}
		}
		flush()
		sb.WriteByte(s[i])
		i++
	}
	flush()
	return sb.String()
}
