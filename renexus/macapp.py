"""Actualizador para macOS: usa el .app oficial de la MX5 como plantilla y le cambia Update.img, Config.json y Background.png.

El .app oficial está firmado y sella esos tres archivos; al cambiarlos hay que quitar la cuarentena y re-firmar con firma
ad-hoc (sin hardened runtime, para que cargue la libusb incluida). Eso solo se puede hacer en un Mac: en otros sistemas
se deja LEEME_MAC.txt con los dos comandos.
"""
import os, shutil, subprocess, sys, zipfile

RES = os.path.join('Contents', 'Resources')
READ_ME = """Actualizador de macOS generado por Renexus
=========================================
1) Copia la carpeta de la app a tu Mac y abre Terminal en esa carpeta.
2) Ejecuta estos dos comandos (quitan la cuarentena y re-firman la app, porque se cambió su contenido):

   xattr -cr "{app}"
   codesign --force --deep -s - "{app}"

3) Pon la pedalera en modo de actualización, conéctala por USB y abre la app.

Si macOS la bloquea igualmente: Ajustes del Sistema > Privacidad y seguridad > "Abrir de todos modos".
"""


def is_app(p):
    return os.path.isdir(p) and os.path.isfile(os.path.join(p, RES, 'Update.img'))


def _find_app(root):
    for d, ds, _ in os.walk(root):
        for n in ds:
            if n.lower().endswith('.app') and is_app(os.path.join(d, n)):
                return os.path.join(d, n)
    return None


def _fix_modes(app):
    for d, _, fs in os.walk(os.path.join(app, 'Contents')):
        for f in fs:
            if os.path.basename(d) == 'MacOS' or f.endswith('.dylib'):
                os.chmod(os.path.join(d, f), 0o755)


def find_template(src, work):
    """Devuelve la ruta de un .app (carpeta .app, carpeta que lo contiene o .zip con un .app dentro) o None."""
    if os.path.isdir(src):
        return src if is_app(src) else _find_app(src)
    if src.lower().endswith('.zip') and zipfile.is_zipfile(src):
        with zipfile.ZipFile(src) as z:
            if not any('.app/' in n for n in z.namelist()):
                return None
            os.makedirs(work, exist_ok=True)
            z.extractall(work)
        app = _find_app(work)
        if app:
            _fix_modes(app)
        return app
    return None


def make_app(template, out_dir, update_img, config, background, log=print):
    """Copia el .app, reemplaza los tres archivos y (en macOS) lo re-firma. Devuelve (ruta_app, ruta_zip, avisos)."""
    name = os.path.basename(template.rstrip('/\\'))
    dst = os.path.join(out_dir, name)
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(template, dst, symlinks=True)
    _fix_modes(dst)
    res = os.path.join(dst, RES)
    shutil.copyfile(update_img, os.path.join(res, 'Update.img'))
    if config:
        shutil.copyfile(config, os.path.join(res, 'Config.json'))
    if background:
        shutil.copyfile(background, os.path.join(res, 'Background.png'))
    avisos = []
    if sys.platform == 'darwin' and shutil.which('codesign'):
        subprocess.run(['xattr', '-cr', dst], check=False)
        r = subprocess.run(['codesign', '--force', '--deep', '-s', '-', dst], capture_output=True, text=True)
        if r.returncode:
            avisos.append('codesign falló (%s). Ejecuta a mano: xattr -cr "%s" && codesign --force --deep -s - "%s"' % (r.stderr.strip(), name, name))
        else:
            log('App re-firmada (ad-hoc).')
    else:
        open(os.path.join(out_dir, 'LEEME_MAC.txt'), 'w', encoding='utf-8').write(READ_ME.format(app=name))
        avisos.append('No estás en macOS: la app no está re-firmada. Mira LEEME_MAC.txt (xattr + codesign en el Mac).')
    zp = os.path.join(out_dir, name + '.zip')
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:   # conserva el bit de ejecución (zipfile.write ya copia el modo)
        for d, ds, fs in os.walk(dst):
            for f in fs:
                p = os.path.join(d, f)
                z.write(p, os.path.relpath(p, out_dir))
    return dst, zp, avisos
