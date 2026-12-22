#!/usr/bin/env python3
"""Arma el paquete "volver a 2.7" para la HeadRush Pedalboard.

Toma el Update.img de la Pedalboard 2.7 (el Forge con Bridge) y le agrega, dentro del rootfs:
  - un paso de primer arranque (mx5-return27.sh, llamado desde runevil) que aparta los datos que dejó la 5.x
    para que Evil 2.7 pueda iniciar, e instala la base de datos del respaldo (o la de fabrica si no hay);
  - opcionalmente los archivos del respaldo hecho con RespaldoEvil (evil.db y, con --con-datos, datos_Evil.tar.gz).
Después de arrancar, hacer un reseteo de fábrica desde la pedalera para evitar conflictos entre archivos.

Uso (Linux/WSL con python3, e2fsprogs y xz):
  python3 armar_volver_2.7.py --base Update.img --salida CARPETA [--respaldo CARPETA_RESPALDO] [--con-datos]

Sin --respaldo arma el paquete "de fabrica": la pedalera arranca con la base de datos de fabrica.
"""
import argparse, datetime, hashlib, json, os, re, shutil, sqlite3, subprocess, sys, tarfile, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fitpatch

VERSION = '2.0.0'
ANCHOR = 'evil_path=/media/az01-internal/Evil\n'
HOOK_LINES = ('# Volver a 2.7: primer arranque (ver /usr/Evil/Scripts/mx5-return27.sh)\n'
              '[ -x /usr/Evil/Scripts/mx5-return27.sh ] && /usr/Evil/Scripts/mx5-return27.sh\n')
PART = 25 * 1024 * 1024


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print(r.stdout, r.stderr)
        sys.exit('ERROR: fallo el comando: %s' % (cmd if isinstance(cmd, str) else ' '.join(cmd)))
    return r.stdout + r.stderr


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def debugfs_cat(img, path):
    return subprocess.run(['debugfs', '-R', 'cat "%s"' % path, img], capture_output=True).stdout


def check_backup(dirp, con_datos):
    """Verifica la carpeta del respaldo y devuelve (ruta evil.db, ruta datos o None)."""
    mf = os.path.join(dirp, 'MANIFEST.json')
    if not os.path.exists(mf):
        sys.exit('ERROR: no hay MANIFEST.json en %s (¿es una carpeta de RespaldoEvil?)' % dirp)
    man = json.load(open(mf, encoding='utf-8'))
    items = {i['file']: i for i in man.get('items', [])}

    def need(name):
        it = items.get(name)
        if not it or it.get('status') != 'ok':
            sys.exit('ERROR: el respaldo no tiene "%s" completo (estado: %s)' % (name, it and it.get('status')))
        p = os.path.join(dirp, name)
        if not os.path.exists(p) or sha256(p) != it['sha256']:
            sys.exit('ERROR: "%s" falta o está corrupto (no coincide con el SHA-256 del manifiesto)' % name)
        return p
    db = need('evil.db')
    c = sqlite3.connect(db)
    try:
        if c.execute('pragma integrity_check').fetchone()[0] != 'ok':
            sys.exit('ERROR: evil.db del respaldo no pasa integrity_check')
        if not c.execute("select 1 from sqlite_master where name='rigs'").fetchone():
            sys.exit('ERROR: evil.db del respaldo no tiene la tabla "rigs": no parece una base de Evil')
    finally:
        c.close()
    datos = None
    if con_datos:
        datos = need('datos_Evil.tar.gz')
        with tarfile.open(datos) as t:
            for m in t:
                n = m.name.lstrip('./')
                if n == 'usb.img' or n.startswith('usb_mnt') or n.startswith('evil.db'):
                    sys.exit('ERROR: datos_Evil.tar.gz contiene "%s" (respaldo hecho con una versión anterior a la 1.0.1). '
                             'Repetí el respaldo con RespaldoEvil 1.0.1 o usá el paquete sin --con-datos.' % n)
    return db, datos


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--base', required=True, help='Update.img de la Pedalboard 2.7')
    ap.add_argument('--salida', required=True, help='carpeta de salida')
    ap.add_argument('--respaldo', help='carpeta creada por RespaldoEvil')
    ap.add_argument('--db', help='evil.db suelto (en lugar de --respaldo)')
    ap.add_argument('--con-datos', action='store_true', help='incluir también datos_Evil.tar.gz del respaldo')
    a = ap.parse_args()
    if a.con_datos and not a.respaldo:
        sys.exit('ERROR: --con-datos necesita --respaldo')
    for t in ('debugfs', 'e2fsck', 'xz'):
        if not shutil.which(t):
            sys.exit('ERROR: falta la herramienta "%s" (instalar e2fsprogs y xz-utils)' % t)

    raw = open(a.base, 'rb').read()
    print('Base: %s  sha1 %s' % (a.base, hashlib.sha1(raw).hexdigest()))
    if not fitpatch.verify(raw):
        sys.exit('ERROR: la base tiene un hash interno incorrecto')
    try:
        _, props = fitpatch.parse(raw)
    except Exception:
        sys.exit('ERROR: "%s" no es un Update.img válido (se espera el archivo completo, no una parte)' % a.base)
    comp = [raw[p[3]:p[3] + p[4]].rstrip(b'\0') for p in props if p[0] == '' and p[1] == 'compatible']
    if comp != [b'inmusic,mg01']:
        sys.exit('ERROR: la base no es de la Pedalboard (compatible=%s, se espera inmusic,mg01)' % comp)

    db = datos = None
    if a.respaldo:
        db, datos = check_backup(a.respaldo, a.con_datos)
        print('Respaldo verificado: evil.db%s' % (' + datos_Evil.tar.gz' if datos else ''))
    elif a.db:
        db = a.db
        c = sqlite3.connect('file:%s?mode=ro' % db, uri=True)
        try:
            if c.execute('pragma integrity_check').fetchone()[0] != 'ok' or not c.execute("select 1 from sqlite_master where name='rigs'").fetchone():
                sys.exit('ERROR: la evil.db no pasa integrity_check o no tiene la tabla rigs')
        finally:
            c.close()
        print('evil.db verificada (%d bytes)' % os.path.getsize(db))

    work = tempfile.mkdtemp(prefix='r27_')
    try:
        xz_in, img = os.path.join(work, 'rootfs.xz'), os.path.join(work, 'rootfs.img')
        open(xz_in, 'wb').write(fitpatch.extract(raw, 'rootfs'))
        run('xz -dc "%s" > "%s"' % (xz_in, img), shell=True)

        runevil = debugfs_cat(img, '/usr/Evil/Scripts/runevil').decode('utf-8')
        if runevil.count(ANCHOR) != 1 or 'mx5-return27' in runevil:
            sys.exit('ERROR: runevil de la base no tiene el formato esperado (¿ya está modificado o no es la 2.7 Forge?)')
        if not debugfs_cat(img, '/usr/Evil/Scripts/mx5bridge-sqlite3'):
            sys.exit('ERROR: la base no trae mx5bridge-sqlite3 (hace falta el firmware Forge con Bridge)')
        new_runevil = runevil.replace(ANCHOR, ANCHOR + HOOK_LINES)

        stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d%H%M')
        tag = sha256(db)[:8] if db else 'sindb'
        pid = 'r27diagncm-%s-%s%s' % (stamp, tag, '-datos' if datos else '')

        files = {}   # destino -> (local, modo)
        def put(dst, data, mode):
            loc = os.path.join(work, 'f%02d' % len(files))
            if isinstance(data, str):
                shutil.copyfile(data, loc)
            else:
                open(loc, 'wb').write(data)
            files[dst] = (loc, mode)
        put('/usr/Evil/Scripts/mx5-return27.sh', os.path.join(HERE, 'mx5-return27.sh'), '0100755')
        put('/usr/Evil/Scripts/mx5-return27-early.sh', os.path.join(HERE, 'mx5-return27-early.sh'), '0100755')
        put('/etc/systemd/system/mx5-return27-early.service', os.path.join(HERE, 'mx5-return27-early.service'), '0100644')
        put('/usr/Evil/Scripts/mx5-diag-net.sh', os.path.join(HERE, 'mx5-diag-net.sh'), '0100755')
        put('/etc/systemd/system/mx5-diag-net.service', os.path.join(HERE, 'mx5-diag-net.service'), '0100644')
        put('/usr/Evil/Scripts/runevil', new_runevil.encode('utf-8'), '0100755')
        put('/usr/Evil/return27/ID', (pid + '\n').encode(), '0100644')
        if db:
            put('/usr/Evil/return27/evil.db', db, '0100644')
        if datos:
            put('/usr/Evil/return27/datos_Evil.tar.gz', datos, '0100644')

        cmds = ['mkdir /usr/Evil/return27', 'rm /usr/Evil/Scripts/mx5-return27.sh', 'rm /usr/Evil/Scripts/runevil',
                'rm /usr/Evil/Scripts/mx5-return27-early.sh', 'rm /usr/Evil/Scripts/mx5-diag-net.sh', 'rm /etc/systemd/system/mx5-diag-net.service',
                'rm /etc/systemd/system/multi-user.target.wants/evil.service',
                'symlink /etc/systemd/system/multi-user.target.wants/mx5-diag-net.service ../mx5-diag-net.service', 'rm /etc/systemd/system/mx5-return27-early.service',
                'symlink /etc/systemd/system/local-fs.target.wants/mx5-return27-early.service ../mx5-return27-early.service']
        for dst, (loc, mode) in files.items():
            cmds += ['write "%s" "%s"' % (loc, dst), 'sif "%s" mode %s' % (dst, mode),
                     'sif "%s" uid 0' % dst, 'sif "%s" gid 0' % dst]
        sc = os.path.join(work, 'debugfs.cmd')
        open(sc, 'w').write('\n'.join(cmds) + '\n')
        subprocess.run(['debugfs', '-w', '-f', sc, img], capture_output=True)
        for dst, (loc, mode) in files.items():
            if debugfs_cat(img, dst) != open(loc, 'rb').read():
                sys.exit('ERROR: la prueba de lectura falló para %s (¿falta espacio en el rootfs?)' % dst)
            st = run(['debugfs', '-R', 'stat "%s"' % dst, img])
            if ('Mode:  %s' % mode[-4:]) not in st or 'User:     0   Group:     0' not in st:
                sys.exit('ERROR: permisos incorrectos en %s' % dst)
        fs = subprocess.run(['e2fsck', '-fn', img], capture_output=True, text=True)
        print(fs.stdout.strip().splitlines()[-1])
        if fs.returncode != 0:
            sys.exit('ERROR: e2fsck no quedó limpio:\n' + fs.stdout + fs.stderr)
        lk = run(['debugfs', '-R', 'stat /etc/systemd/system/local-fs.target.wants/mx5-return27-early.service', img])
        if 'Fast link dest: "../mx5-return27-early.service"' not in lk:
            sys.exit('ERROR: no se creó el enlace de habilitación de la unidad temprana:\n' + lk)
        w = run(['debugfs', '-R', 'ls /etc/systemd/system/multi-user.target.wants', img])
        if 'evil.service' in w or 'mx5-diag-net.service' not in w:
            sys.exit('ERROR: habilitacion de servicios incorrecta:\n' + w)
        print('%d archivos escritos y verificados en el rootfs (+ enlace de la unidad temprana)' % len(files))

        xz_out = os.path.join(work, 'rootfs_new.xz')
        run('xz -zc -T2 --check=crc32 --block-size=134217728 --lzma2=preset=6e,dict=64MiB "%s" > "%s"' % (img, xz_out), shell=True)
        run('xz -dc "%s" | cmp - "%s"' % (xz_out, img), shell=True)
        new = fitpatch.replace_image(raw, 'rootfs', open(xz_out, 'rb').read())
        if not fitpatch.verify(new):
            sys.exit('ERROR: la imagen final tiene un hash incorrecto')
        for im in ('splash', 'recoverysplash'):
            assert fitpatch.extract(new, im) == fitpatch.extract(raw, im)

        os.makedirs(a.salida, exist_ok=True)
        full = os.path.join(a.salida, 'Update.img')
        open(full, 'wb').write(new)
        names = []
        for i in range(0, len(new), PART):
            n = 'Update.img.%03d' % (i // PART)
            open(os.path.join(a.salida, n), 'wb').write(new[i:i + PART])
            names.append(n)
        os.remove(full)
        cfg = os.path.join(os.path.dirname(os.path.abspath(a.base)), 'Config.json')
        if os.path.exists(cfg):
            c = json.load(open(cfg, encoding='utf-8'))
            c['config']['appName'] = 'HeadRush Pedalboard: DIAGNOSTICO 2.7 NCM (%s)' % pid
            c['config']['startButtonText'] = 'Diagnostico 2.7 NCM'
            json.dump(c, open(os.path.join(a.salida, 'Config.json'), 'w', encoding='utf-8'), indent=4, ensure_ascii=False)
            names.append('Config.json')
        with open(os.path.join(a.salida, 'SHA256SUMS'), 'w') as f:
            for n in names:
                f.write('%s  %s\n' % (sha256(os.path.join(a.salida, n)), n))
        open(os.path.join(a.salida, 'LEEME_volver_2.7.txt'), 'w', encoding='utf-8').write(leeme(pid, db, datos, names, len(new)))
        print('Listo: %s  (ID %s, %d partes)' % (a.salida, pid, len([n for n in names if n.startswith('Update')])))
    finally:
        shutil.rmtree(work, ignore_errors=True)


def leeme(pid, db, datos, names, size):
    return '''VOLVER A LA 2.7 (Pedalboard)  -  paquete %s

Contenido: Update.img de la Pedalboard 2.7 (Forge con Bridge) + paso de primer arranque para poder iniciar sobre datos de la 5.x.
Respaldo incluido: %s

Instalación
  1. Unir las partes en orden (Windows: copy /b Update.img.000+Update.img.001+... Update.img) y comprobar con SHA256SUMS.
  2. Ponerlo en la carpeta del actualizador (junto a FirmwareUpdater.exe) y actualizar con el actualizador o el modo recuperación.
  3. Primer arranque: antes de iniciar Evil, la pedalera aparta los datos de la 5.x a /media/az01-internal/pre-2.7-%s
     (se mueven, no se borran), instala la base de datos del respaldo (o la de fábrica) y arranca la 2.7.
  4. Una vez que arranque, hacer un RESETEO DE FÁBRICA desde la pedalera para evitar conflictos entre archivos.
     (El reseteo de fábrica borra Resources y el contenido del disco USB; la carpeta pre-2.7-* queda, es solo un resguardo.)

Notas
  - El respaldo no incluye el contenido del disco USB de la pedalera (usb.img): eso se copia aparte, por modo disco.
  - La 2.7 que se instala es la de este paquete (Forge con Bridge); el respaldo del sistema (.img.gz) guarda el original exacto.
  - Si algo sale mal, la pedalera conserva el modo recuperación (footswitch 1+2) para reinstalar.
''' % (pid, ('evil.db' + (' + datos_Evil.tar.gz' if datos else '')) if db else 'ninguno (arranca con la base de fábrica)', pid)


if __name__ == '__main__':
    main()
