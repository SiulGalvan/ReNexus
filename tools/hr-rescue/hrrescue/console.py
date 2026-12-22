"""Cliente de la consola de diagnóstico (192.168.7.1:2323) - reemplaza al "ssh": la firmware 2.7 no trae sshd."""
import socket, sys, threading, time

HOST, PORT = '192.168.7.1', 2323


def run(cmds, wait=3.0, host=HOST, port=PORT):
    """Envía los comandos uno a uno y devuelve toda la salida (texto)."""
    s = socket.create_connection((host, port), timeout=10)
    s.settimeout(0.5)
    out = bytearray()

    def rd(t):
        end = time.time() + t
        while time.time() < end:
            try:
                d = s.recv(65536)
                if not d:
                    return False
                out.extend(d)
                end = time.time() + t
            except socket.timeout:
                pass
        return True
    rd(1.0)
    for c in cmds:
        s.sendall((c + '\n').encode())
        rd(wait)
    s.close()
    return out.decode('utf-8', 'replace')


def interactive(host=HOST, port=PORT):
    s = socket.create_connection((host, port))

    def rx():
        while True:
            try:
                d = s.recv(65536)
            except OSError:
                break
            if not d:
                break
            sys.stdout.write(d.decode('utf-8', 'replace'))
            sys.stdout.flush()
    threading.Thread(target=rx, daemon=True).start()
    try:
        for line in sys.stdin:
            s.sendall(line.encode())
    except KeyboardInterrupt:
        pass
    s.close()


def reboot_loader(host=HOST, port=PORT):
    """Reinicia la pedalera en modo actualización de firmware (como el menú "Firmware update").
    Usa 'reboot loader': el mismo comando que ejecuta el script evil de la firmware. La conexión se corta."""
    try:
        return run(['sync', 'reboot loader'], wait=1.0, host=host, port=port)
    except OSError:
        raise


SUGGESTED = [
    'uptime', 'cat /tmp/hr-rescue-net.log', 'df -h /media/az01-internal',
    'ls -la /media/az01-internal', 'mount | grep -e az01 -e overlay',
    'journalctl -b --no-pager | grep -i -e hr-rescue -e fail -e error -e overlay -e az01 | tail -80',
    'systemctl --failed --no-pager', 'systemctl status evil.service --no-pager',
]


def filter_serial(text):
    """Quita las líneas con 'serial' (el log del kernel puede incluir el número de serie)."""
    return '\n'.join(l for l in text.splitlines() if 'serial' not in l.lower())
