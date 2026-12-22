//go:build !windows

package main

import (
	"errors"
	"strings"
)

func ListPorts() ([]string, []string, error) {
	return nil, nil, errors.New("el acceso MIDI solo está disponible en Windows")
}

func OpenPorts(string, string) (Transport, error) {
	return nil, errors.New("el acceso MIDI solo está disponible en Windows")
}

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
