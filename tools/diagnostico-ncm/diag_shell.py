#!/usr/bin/env python3
"""Consola minima hacia la pedalera en modo diagnostico (192.168.7.1:2323).
Antes: poner el adaptador de red de la pedalera en 192.168.7.2 / 255.255.255.0 (sin puerta de enlace).
Uso interactivo:      python diag_shell.py
Un comando:           python diag_shell.py "ls /media/az01-internal"
Lee desde un archivo: python diag_shell.py -f comandos.txt   (salida a pantalla; redirigir con > salida.txt)"""
import socket, sys, time, threading
HOST, PORT = '192.168.7.1', 2323
def run(cmds, wait=3.0):
    s = socket.create_connection((HOST, PORT), timeout=10)
    s.settimeout(0.5)
    out = bytearray()
    def rd(t):
        end = time.time() + t
        while time.time() < end:
            try:
                d = s.recv(65536)
                if not d: return False
                out.extend(d); end = time.time() + t
            except socket.timeout: pass
        return True
    rd(1.0)
    for c in cmds:
        s.sendall((c + '\n').encode()); rd(wait)
    s.close()
    return out.decode('utf-8', 'replace')
if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['-f']:
        cmds = [l.rstrip('\n') for l in open(a[1], encoding='utf-8') if l.strip()]
        print(run(cmds))
    elif a:
        print(run([' '.join(a)]))
    else:
        s = socket.create_connection((HOST, PORT))
        def rx():
            while True:
                d = s.recv(65536)
                if not d: break
                sys.stdout.write(d.decode('utf-8', 'replace')); sys.stdout.flush()
        threading.Thread(target=rx, daemon=True).start()
        for line in sys.stdin: s.sendall(line.encode())
