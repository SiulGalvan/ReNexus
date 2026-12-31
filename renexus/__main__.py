"""Lanzador de línea de comandos. Todavía no hay interfaz gráfica: construye con NexusCore y los módulos de este repositorio."""
import argparse, json, os, re, shutil, sys, tempfile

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


def write_versioned_config(src, dst_dir, version):
    """Copia Config.json a dst_dir con el texto del botón 'Install ReNexus <version>' (misma versión que el repositorio)."""
    c = json.load(open(src, encoding='utf-8'))
    c['config']['startButtonText'] = 'Install ReNexus %s' % version
    dst = os.path.join(dst_dir, 'Config.json')
    with open(dst, 'w', encoding='utf-8') as f:
        json.dump(c, f, indent=4, ensure_ascii=False)
        f.write('\n')
    return dst


def stage_modules(include_beta):
    """Copia a una carpeta temporal los módulos a usar: todos los estables y, con --beta, también los beta."""
    stage = tempfile.mkdtemp(prefix='renexus_mods_')
    for name in sorted(os.listdir(MODULES)):
        mj = os.path.join(MODULES, name, 'module.json')
        if not os.path.isfile(mj):
            continue
        with open(mj, encoding='utf-8') as f:
            beta = json.load(f).get('beta')
        if beta and not include_beta:
            continue
        shutil.copytree(os.path.join(MODULES, name), os.path.join(stage, name), ignore=shutil.ignore_patterns('__pycache__'))
    return stage


def main(argv=None):
    ap = argparse.ArgumentParser(prog='renexus', description='Renexus %s' % VERSION)
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build', help='construir un Update.img con todos los módulos (o los elegidos)')
    b.add_argument('--flex', required=True)
    b.add_argument('--mx5', required=True)
    b.add_argument('--out', required=True)
    b.add_argument('--sqlite3', required=True, help='sqlite3 ARM estático (módulo diag)')
    b.add_argument('--net-mode', choices=['rndis', 'ecm', 'ncm', 'auto'], default='rndis',
                   help='modo de red USB por defecto (nexusnet): rndis=Windows 10, ncm=Windows 11, ecm=macOS/Android')
    b.add_argument('--ssh-pubkey', help='ruta a TU clave pública (.pub); opcional. Nunca la privada')
    b.add_argument('--beta', action='store_true', help='incluir también los módulos beta (por defecto quedan fuera)')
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
        params = {'sqlite3': a.sqlite3, 'net_mode': a.net_mode}
        if a.ssh_pubkey:
            txt = open(a.ssh_pubkey, encoding='utf-8').read().strip()
            if 'PRIVATE KEY' in txt:
                raise SystemExit('Ese archivo es una clave PRIVADA. Aporta la pública (.pub).')
            params['ssh_pubkey'] = txt
        pkg = {'folder': 'FirmwareUpdater', 'config': os.path.join(ASSETS, 'Config.json'),
               'background': os.path.join(ASSETS, 'Background.png')}
        from . import macapp
        mac_work = tempfile.mkdtemp(prefix='renexus_mac_')
        mac_tpl = macapp.find_template(a.mx5, os.path.join(mac_work, 'mx5'))   # --mx5 puede ser el .app (o .zip con .app) de macOS
        if mac_tpl:
            a.mx5 = os.path.join(mac_tpl, macapp.RES)
            pkg = None
        flex_app = macapp.find_template(a.flex, os.path.join(mac_work, 'flex'))   # idem para la base Flex Prime de macOS
        if flex_app:
            a.flex = os.path.join(flex_app, macapp.RES)
        stage = stage_modules(a.beta)
        reset = os.path.isdir(os.path.join(stage, 'factory-reset'))
        cfg_dir = tempfile.mkdtemp(prefix='renexus_cfg_')
        try:
            cfg_path = write_versioned_config(os.path.join(ASSETS, 'Config.json'), cfg_dir, VERSION)
            if pkg:
                pkg['config'] = cfg_path
            dst, rep = B.build(a.flex, a.mx5, a.out, [stage], params, package=pkg)
        finally:
            shutil.rmtree(stage, ignore_errors=True)
        from . import splash
        splash.apply(dst, os.path.join(ASSETS, 'splash_mx5.bgra.xz'), a.out, rep)
        if mac_tpl:
            app, zp, avisos = macapp.make_app(mac_tpl, a.out, dst, cfg_path, os.path.join(ASSETS, 'Background.png'))
            rep['avisos'] = rep.get('avisos', []) + avisos
            dst = app
            print('Zip para macOS:', zp)
        shutil.rmtree(mac_work, ignore_errors=True)
        shutil.rmtree(cfg_dir, ignore_errors=True)
        print('Listo:', dst)
        if reset:
            print('AVISO: este paquete hace un RESET DE FÁBRICA en el primer arranque: borra TODOS los datos de la pedalera '
                  '(presets, base de datos, disco USB y ajustes). Haz un respaldo antes.')
        print('sha256:', rep['salida']['Update.img_sha256'])
        for w in rep.get('avisos', []):
            print('AVISO:', w)
        return 0
    except (B.BuildError, B.Conflict, ValueError) as e:
        print('ERROR:', e, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
