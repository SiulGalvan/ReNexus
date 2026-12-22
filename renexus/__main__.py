"""Lanzador de línea de comandos. Todavía no hay interfaz gráfica: construye con NexusCore y los módulos de este repositorio."""
import argparse, os, re, sys

from . import VERSION

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULES = os.path.join(ROOT, 'modules')
ASSETS = os.path.join(ROOT, 'assets')


def read_lock():
    d = {}
    for line in open(os.path.join(ROOT, 'nexuscore.lock'), encoding='utf-8'):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        if '=' in line:
            k, v = line.split('=', 1)
            d[k.strip()] = v.strip()
        else:
            d['nexuscore'] = line.replace('nexuscore', '', 1).strip()
    return d


def _ver(v):
    return tuple(int(x) for x in re.findall(r'\d+', v)[:3])


def locate_nexuscore():
    """NexusCore: instalado, en NEXUSCORE_PATH o en la carpeta hermana ../nexuscore."""
    for p in (os.environ.get('NEXUSCORE_PATH'), os.path.join(os.path.dirname(ROOT), 'nexuscore')):
        if p and os.path.isdir(os.path.join(p, 'nexuscore')) and p not in sys.path:
            sys.path.insert(0, p)
            break
    try:
        import nexuscore
    except ImportError:
        raise SystemExit('No encuentro NexusCore. Clónalo junto a este repositorio (../nexuscore), instálalo o define NEXUSCORE_PATH.')
    lock = read_lock()
    spec = lock.get('nexuscore', '')
    m = re.match(r'>=\s*([\d.]+)\s*,\s*<\s*([\d.]+)', spec)
    if m and not (_ver(m.group(1)) <= _ver(nexuscore.VERSION) < _ver(m.group(2))):
        raise SystemExit('NexusCore %s no cumple nexuscore.lock (%s).' % (nexuscore.VERSION, spec))
    if str(nexuscore.API_VERSION) != lock.get('api', str(nexuscore.API_VERSION)):
        raise SystemExit('NexusCore habla la API %s y este Renexus espera la %s.' % (nexuscore.API_VERSION, lock.get('api')))
    return nexuscore


def main(argv=None):
    ap = argparse.ArgumentParser(prog='renexus', description='Renexus %s' % VERSION)
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build', help='construir un Update.img con todos los módulos (o los elegidos)')
    b.add_argument('--flex', required=True)
    b.add_argument('--mx5', required=True)
    b.add_argument('--out', required=True)
    b.add_argument('--sqlite3', required=True, help='sqlite3 ARM estático (módulo diag)')
    b.add_argument('--ssh-pubkey', help='ruta a TU clave pública (.pub); opcional. Nunca la privada')
    sub.add_parser('check', help='comprobar choques entre módulos')
    a = ap.parse_args(argv)
    nx = locate_nexuscore()
    from nexuscore import build as B
    try:
        if a.cmd == 'check':
            mods = B.load_modules([MODULES])
            B.check_declared(mods)
            print('Sin choques entre %d módulo(s): %s' % (len(mods), ', '.join(m[1] for m in mods)))
            return 0
        params = {'sqlite3': a.sqlite3}
        if a.ssh_pubkey:
            txt = open(a.ssh_pubkey, encoding='utf-8').read().strip()
            if 'PRIVATE KEY' in txt:
                raise SystemExit('Ese archivo es una clave PRIVADA. Aporta la pública (.pub).')
            params['ssh_pubkey'] = txt
        pkg = {'folder': 'FirmwareUpdater', 'config': os.path.join(ASSETS, 'Config.json'),
               'background': os.path.join(ASSETS, 'Background.png')}
        dst, rep = B.build(a.flex, a.mx5, a.out, [MODULES], params, package=pkg)
        print('Listo:', dst)
        print('sha256:', rep['salida']['Update.img_sha256'])
        for w in rep.get('avisos', []):
            print('AVISO:', w)
        return 0
    except (B.BuildError, B.Conflict, ValueError) as e:
        print('ERROR:', e, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
