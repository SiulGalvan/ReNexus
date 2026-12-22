import argparse, json, os, sys

from . import VERSION
from . import build as B


def main(argv=None):
    ap = argparse.ArgumentParser(prog='nexuscore', description='NexusCore %s: Flex Prime 5.2.0 -> MX5' % VERSION)
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build', help='construir un Update.img')
    b.add_argument('--flex', required=True, help='Update.img, carpeta o actualizador .exe de la Flex Prime 5.2.0')
    b.add_argument('--mx5', required=True, help='Update.img, carpeta o actualizador .exe de la MX5 2.7')
    b.add_argument('--out', required=True)
    b.add_argument('--modules', action='append', default=[], help='carpeta con módulos (repetible)')
    b.add_argument('--param', action='append', default=[], help='clave=valor para los módulos (repetible)')
    b.add_argument('--now', type=int, help='fecha fija (epoch) para el ext4')
    b.add_argument('--package-config', help='Config.json para la carpeta del actualizador (activa el paquete)')
    b.add_argument('--package-background', help='imagen PNG de fondo del actualizador')
    b.add_argument('--package-folder', default='FirmwareUpdater', help='nombre de la carpeta del actualizador')
    c = sub.add_parser('check', help='comprobar choques entre módulos sin necesitar ninguna imagen')
    c.add_argument('--modules', action='append', default=[])
    a = ap.parse_args(argv)
    try:
        if a.cmd == 'check':
            mods = B.load_modules(a.modules)
            B.check_declared(mods)
            print('Sin choques entre %d módulo(s): %s' % (len(mods), ', '.join(m[1] for m in mods)))
            return 0
        params = dict(p.split('=', 1) for p in a.param)
        pkg = {'folder': a.package_folder, 'config': a.package_config, 'background': a.package_background} \
            if (a.package_config or a.package_background) else None
        dst, rep = B.build(a.flex, a.mx5, a.out, a.modules, params, now=a.now, package=pkg)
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
