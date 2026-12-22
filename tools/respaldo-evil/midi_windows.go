//go:build windows

package main

// Transporte SysEx sobre winmm.dll (la misma API que usan mido/python-rtmidi en Windows).

import (
	"fmt"
	"strings"
	"syscall"
	"time"
	"unsafe"
)

var (
	winmm    = syscall.NewLazyDLL("winmm.dll")
	kernel32 = syscall.NewLazyDLL("kernel32.dll")

	pInNum     = winmm.NewProc("midiInGetNumDevs")
	pInCaps    = winmm.NewProc("midiInGetDevCapsW")
	pInOpen    = winmm.NewProc("midiInOpen")
	pInClose   = winmm.NewProc("midiInClose")
	pInStart   = winmm.NewProc("midiInStart")
	pInReset   = winmm.NewProc("midiInReset")
	pInPrep    = winmm.NewProc("midiInPrepareHeader")
	pInUnprep  = winmm.NewProc("midiInUnprepareHeader")
	pInAdd     = winmm.NewProc("midiInAddBuffer")
	pOutNum    = winmm.NewProc("midiOutGetNumDevs")
	pOutCaps   = winmm.NewProc("midiOutGetDevCapsW")
	pOutOpen   = winmm.NewProc("midiOutOpen")
	pOutClose  = winmm.NewProc("midiOutClose")
	pOutReset  = winmm.NewProc("midiOutReset")
	pOutPrep   = winmm.NewProc("midiOutPrepareHeader")
	pOutUnprep = winmm.NewProc("midiOutUnprepareHeader")
	pOutLong   = winmm.NewProc("midiOutLongMsg")

	pCreateEvent = kernel32.NewProc("CreateEventW")
	pWaitObj     = kernel32.NewProc("WaitForSingleObject")
	pCloseHandle = kernel32.NewProc("CloseHandle")
)

const (
	callbackEvent = 0x00050000
	mhdrDone      = 0x1
	nBufs         = 64
	bufSize       = 2048
)

type midiHdr struct {
	lpData          uintptr
	dwBufferLength  uint32
	dwBytesRecorded uint32
	dwUser          uintptr
	dwFlags         uint32
	lpNext          uintptr
	reserved        uintptr
	dwOffset        uint32
	dwReserved      [8]uintptr
}

type midiInCaps struct {
	wMid, wPid     uint16
	vDriverVersion uint32
	name           [32]uint16
	dwSupport      uint32
}

type midiOutCaps struct {
	wMid, wPid                                 uint16
	vDriverVersion                             uint32
	name                                       [32]uint16
	wTechnology, wVoices, wNotes, wChannelMask uint16
	dwSupport                                  uint32
}

func mmErr(what string, r uintptr) error {
	switch uint32(r) {
	case 4:
		return fmt.Errorf("%s: el puerto MIDI está ocupado por otro programa (cerrá MX-Edit, editores o DAW que lo usen)", what)
	case 2:
		return fmt.Errorf("%s: puerto MIDI inexistente (¿se desconectó la pedalera?)", what)
	}
	return fmt.Errorf("%s: error de winmm %d", what, uint32(r))
}

func ListPorts() (ins, outs []string, err error) {
	n, _, _ := pInNum.Call()
	for i := 0; i < int(n); i++ {
		var c midiInCaps
		r, _, _ := pInCaps.Call(uintptr(i), uintptr(unsafe.Pointer(&c)), unsafe.Sizeof(c))
		if r != 0 {
			ins = append(ins, fmt.Sprintf("(puerto %d)", i))
			continue
		}
		ins = append(ins, syscall.UTF16ToString(c.name[:]))
	}
	n, _, _ = pOutNum.Call()
	for i := 0; i < int(n); i++ {
		var c midiOutCaps
		r, _, _ := pOutCaps.Call(uintptr(i), uintptr(unsafe.Pointer(&c)), unsafe.Sizeof(c))
		if r != 0 {
			outs = append(outs, fmt.Sprintf("(puerto %d)", i))
			continue
		}
		outs = append(outs, syscall.UTF16ToString(c.name[:]))
	}
	return
}

type winmmTransport struct {
	hIn, hOut uintptr
	ev        uintptr
	hdrs      [nBufs]*midiHdr
	bufs      [nBufs][]byte
	next      int
	closed    bool
}

func OpenPorts(inName, outName string) (Transport, error) {
	ins, outs, _ := ListPorts()
	inID, outID := -1, -1
	for i, n := range ins {
		if n == inName {
			inID = i
		}
	}
	for i, n := range outs {
		if n == outName {
			outID = i
		}
	}
	if inID < 0 || outID < 0 {
		return nil, fmt.Errorf("no se encontraron los puertos MIDI elegidos")
	}
	t := &winmmTransport{}
	ev, _, _ := pCreateEvent.Call(0, 0, 0, 0)
	t.ev = ev
	r, _, _ := pInOpen.Call(uintptr(unsafe.Pointer(&t.hIn)), uintptr(inID), ev, 0, callbackEvent)
	if r != 0 {
		pCloseHandle.Call(ev)
		return nil, mmErr("abrir entrada MIDI", r)
	}
	r, _, _ = pOutOpen.Call(uintptr(unsafe.Pointer(&t.hOut)), uintptr(outID), 0, 0, 0)
	if r != 0 {
		pInClose.Call(t.hIn)
		pCloseHandle.Call(ev)
		return nil, mmErr("abrir salida MIDI", r)
	}
	for i := 0; i < nBufs; i++ {
		t.bufs[i] = make([]byte, bufSize)
		t.hdrs[i] = &midiHdr{lpData: uintptr(unsafe.Pointer(&t.bufs[i][0])), dwBufferLength: bufSize}
		if err := t.arm(i); err != nil {
			t.Close()
			return nil, err
		}
	}
	if r, _, _ := pInStart.Call(t.hIn); r != 0 {
		t.Close()
		return nil, mmErr("iniciar entrada MIDI", r)
	}
	return t, nil
}

func (t *winmmTransport) arm(i int) error {
	h := t.hdrs[i]
	h.dwBytesRecorded = 0
	h.dwFlags = 0
	if r, _, _ := pInPrep.Call(t.hIn, uintptr(unsafe.Pointer(h)), unsafe.Sizeof(*h)); r != 0 {
		return mmErr("preparar búfer de entrada", r)
	}
	if r, _, _ := pInAdd.Call(t.hIn, uintptr(unsafe.Pointer(h)), unsafe.Sizeof(*h)); r != 0 {
		return mmErr("agregar búfer de entrada", r)
	}
	return nil
}

func (t *winmmTransport) Send(payload []byte) error {
	if t.closed {
		return fmt.Errorf("puerto cerrado")
	}
	msg := make([]byte, 0, len(payload)+2)
	msg = append(msg, 0xF0)
	msg = append(msg, payload...)
	msg = append(msg, 0xF7)
	h := &midiHdr{lpData: uintptr(unsafe.Pointer(&msg[0])), dwBufferLength: uint32(len(msg)), dwBytesRecorded: uint32(len(msg))}
	sz := unsafe.Sizeof(*h)
	if r, _, _ := pOutPrep.Call(t.hOut, uintptr(unsafe.Pointer(h)), sz); r != 0 {
		return mmErr("preparar salida", r)
	}
	if r, _, _ := pOutLong.Call(t.hOut, uintptr(unsafe.Pointer(h)), sz); r != 0 {
		pOutUnprep.Call(t.hOut, uintptr(unsafe.Pointer(h)), sz)
		return mmErr("enviar SysEx", r)
	}
	deadline := time.Now().Add(10 * time.Second)
	for h.dwFlags&mhdrDone == 0 {
		if time.Now().After(deadline) {
			return fmt.Errorf("el envío SysEx no terminó")
		}
		time.Sleep(time.Millisecond)
	}
	pOutUnprep.Call(t.hOut, uintptr(unsafe.Pointer(h)), sz)
	_ = msg[0]
	return nil
}

func (t *winmmTransport) take() ([]byte, bool) {
	h := t.hdrs[t.next]
	if h.dwFlags&mhdrDone == 0 {
		return nil, false
	}
	n := int(h.dwBytesRecorded)
	var out []byte
	if n >= 2 && n <= bufSize {
		b := t.bufs[t.next][:n]
		if b[0] == 0xF0 && b[n-1] == 0xF7 {
			out = append([]byte{}, b[1:n-1]...)
		}
	}
	pInUnprep.Call(t.hIn, uintptr(unsafe.Pointer(h)), unsafe.Sizeof(*h))
	t.arm(t.next)
	t.next = (t.next + 1) % nBufs
	return out, true
}

func (t *winmmTransport) Recv(timeout time.Duration) ([]byte, error) {
	deadline := time.Now().Add(timeout)
	for {
		for {
			out, ok := t.take()
			if !ok {
				break
			}
			if out != nil {
				return out, nil
			}
		}
		left := time.Until(deadline)
		if left <= 0 {
			return nil, errTimeout
		}
		ms := uintptr(left / time.Millisecond)
		if ms > 5 {
			ms = 5
		}
		pWaitObj.Call(t.ev, ms)
	}
}

func (t *winmmTransport) Drain() {
	for {
		_, ok := t.take()
		if !ok {
			return
		}
	}
}

func (t *winmmTransport) Close() error {
	if t.closed {
		return nil
	}
	t.closed = true
	pInReset.Call(t.hIn)
	for i := 0; i < nBufs; i++ {
		if t.hdrs[i] != nil {
			pInUnprep.Call(t.hIn, uintptr(unsafe.Pointer(t.hdrs[i])), unsafe.Sizeof(*t.hdrs[i]))
		}
	}
	pInClose.Call(t.hIn)
	pOutReset.Call(t.hOut)
	pOutClose.Call(t.hOut)
	pCloseHandle.Call(t.ev)
	return nil
}

// AutoPick elige el par de puertos de la pedalera por nombre (como MX-Edit).
func AutoPick(ins, outs []string) (string, string, bool) {
	kw := []string{"mx5", "headrush", "gadget", "f_midi", "midi function"}
	pick := func(names []string) (string, int) {
		var hit string
		n := 0
		for _, s := range names {
			l := strings.ToLower(s)
			for _, k := range kw {
				if strings.Contains(l, k) {
					hit = s
					n++
					break
				}
			}
		}
		return hit, n
	}
	i, ni := pick(ins)
	o, no := pick(outs)
	return i, o, ni == 1 && no == 1
}
