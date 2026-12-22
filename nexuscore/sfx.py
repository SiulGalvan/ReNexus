"""Extrae el Update.img de un actualizador oficial de HeadRush (.exe autoextraíble 7z)."""
import lzma, os, shutil, zlib

from .vendor import sevenzip

SIG7Z = b"7z\xbc\xaf\x27\x1c"


class Fail(Exception):
    pass


def sfx_archive(exe):
    d = open(exe, 'rb').read()
    i = -1
    while True:
        i = d.find(SIG7Z, i + 1)
        if i < 0:
            raise Fail('%s no parece un updater de HeadRush (no hay archivo 7z dentro)' % exe)
        hdr = d[i + 12:i + 32]
        if len(hdr) == 20 and zlib.crc32(hdr) == int.from_bytes(d[i + 8:i + 12], 'little'):
            return d[i:]


def extract_7z(archive, dest):
    import subprocess
    try:
        sevenzip.extract(open(archive, 'rb').read(), dest)
        if os.path.exists(os.path.join(dest, 'Update.img')):
            return
        why = ['integrado: no hay Update.img en el archivo']
    except (sevenzip.Error, lzma.LZMAError, MemoryError) as e:
        why = ['integrado: %s' % e]
    tools = []
    for exe in ('7z', '7za', '7zz'):
        if shutil.which(exe):
            tools.append([exe, 'x', '-y', '-o' + dest, archive])
    if shutil.which('bsdtar'):
        tools.append(['bsdtar', '-xf', archive, '-C', dest])
    flags = 0x08000000 if os.name == 'nt' else 0
    for cmd in tools:
        try:
            r = subprocess.run(cmd, capture_output=True, creationflags=flags)
        except OSError as e:
            why.append('%s: %s' % (os.path.basename(cmd[0]), e))
            continue
        if r.returncode == 0 and os.path.exists(os.path.join(dest, 'Update.img')):
            return
        why.append('%s: código %d' % (os.path.basename(cmd[0]), r.returncode))
    raise Fail('No se pudo desempaquetar el updater:\n  ' + '\n  '.join(why))




def unpack(src, work):
    """Devuelve la ruta de un Update.img a partir de: Update.img, carpeta con Update.img o actualizador .exe."""
    if os.path.isdir(src):
        p = os.path.join(src, 'Update.img')
        if not os.path.exists(p):
            raise Fail('No hay Update.img en la carpeta %s' % src)
        return p
    low = src.lower()
    if low.endswith('.img') or os.path.basename(low).startswith('update.img'):
        return src
    os.makedirs(work, exist_ok=True)
    archive = os.path.join(work, 'updater.7z')
    open(archive, 'wb').write(sfx_archive(src))
    d = os.path.join(work, 'updater')
    os.makedirs(d, exist_ok=True)
    extract_7z(archive, d)
    os.remove(archive)
    return os.path.join(d, 'Update.img')
