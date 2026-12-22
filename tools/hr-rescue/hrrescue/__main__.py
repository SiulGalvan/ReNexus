import argparse, os, sys

from . import VERSION, core, console


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        from . import gui
        return gui.main()
    ap = argparse.ArgumentParser(prog='hrrescue', description='HeadRush Rescue %s' % VERSION)
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build', help='generar un Update.img de rescate')
    b.add_argument('--model', choices=[m['key'] for m in core.MODELS.values()], help='modelo (para descargar el oficial)')
    b.add_argument('--src', help='archivo propio: Update.img, carpeta, updater .exe o .zip (sin esto se descarga el oficial)')
    b.add_argument('--wipe', action='store_true', help='Volver v3: borrar los datos de la partición')
    b.add_argument('--yes', action='store_true', help='confirmar que --wipe borra todo (obligatorio con --wipe)')
    b.add_argument('--db', help='evil.db a restaurar después del borrado')
    b.add_argument('--net', choices=['ncm', 'rndis', 'ecm'], help='red USB + consola de diagnóstico (Evil no arranca)')
    b.add_argument('--keep-evil', action='store_true', help='con --net: dejar que Evil arranque (puede pelear por el puerto USB)')
    b.add_argument('--out', help='carpeta donde crear el resultado (por defecto, la actual)')
    v = sub.add_parser('validate', help='validar un Update.img')
    v.add_argument('file')
    c = sub.add_parser('console', help='consola de diagnóstico (192.168.7.1:2323)')
    c.add_argument('-f', dest='file', help='archivo con comandos (uno por línea); si falta, modo interactivo')
    c.add_argument('--suggested', action='store_true', help='ejecutar los comandos de diagnóstico sugeridos')
    c.add_argument('--reboot-loader', action='store_true', help='reiniciar la pedalera en modo actualización de firmware (reboot loader)')
    c.add_argument('--keep-serial', action='store_true', help='no quitar líneas con "serial" de la salida')
    a = ap.parse_args(argv)
    if a.cmd == 'build':
        if a.wipe and not a.yes:
            ap.error('--wipe borra TODOS los datos de la pedalera en el primer arranque: confirma con --yes')
        if not a.model and not a.src:
            ap.error('indica --model (descarga oficial) o --src')
        opts = core.Options(wipe=a.wipe, db=a.db, net=a.net, no_evil=(False if a.keep_evil else None))
        try:
            out, rep, model = core.build(a.src, a.model, opts, out_parent=a.out, base_dir=os.getcwd())
        except core.Fail as e:
            print('\nERROR: %s' % e)
            return 2
        print('\n' + rep.text())
        print('Carpeta: %s' % out)
        return 0 if rep.valid else 3
    if a.cmd == 'validate':
        rep = core.validate(open(a.file, 'rb').read(), deep=False)
        print(rep.text())
        return 0 if rep.valid else 3
    if a.cmd == 'console':
        if a.reboot_loader:
            console.reboot_loader()
            print('Orden enviada: la pedalera debería reiniciar en modo actualización. Espera unos segundos y abre FirmwareUpdater.exe.')
            return 0
        if a.file or a.suggested:
            cmds = console.SUGGESTED if a.suggested else [l.rstrip('\n') for l in open(a.file, encoding='utf-8') if l.strip()]
            out = console.run(cmds)
            print(out if a.keep_serial else console.filter_serial(out))
        else:
            console.interactive()
        return 0


if __name__ == '__main__':
    sys.exit(main())
