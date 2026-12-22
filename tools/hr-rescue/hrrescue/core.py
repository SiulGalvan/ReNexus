"""HeadRush Rescue - Kernlogik (ohne GUI): Firmware beschaffen, Rettungs-Optionen in das rootfs
schreiben, Ergebnis pruefen. Reines Python 3 (Standardbibliothek); entpacken, ext4 schreiben und
xz-Kompression mit den mitgelieferten Modulen aus vendor/ (MIT, TicT4x), kein HeadRush-Code wird
mitgeliefert: Die Firmware kommt vom offiziellen inMusic-Server bzw. von der Datei des Nutzers."""
import hashlib, json, lzma, os, shutil, sqlite3, struct, sys, tempfile, time, urllib.request, zipfile, zlib
from dataclasses import dataclass
from typing import Optional

from . import VERSION
from .ext4x import Ext4X
from .vendor import fitpatch, sevenzip, xzblocks
from .vendor.ext4 import Ext4Error

HERE = os.path.dirname(os.path.abspath(__file__))
PAYLOAD = os.path.join(HERE, 'payload')
CDN = 'https://cdn.inmusicbrands.com/HeadRush/FW/Aug24_Firmware_Updates/'
SIG7Z = b"7z\xbc\xaf\x27\x1c"
UPDATER_FILES = ('FirmwareUpdater.exe', 'libusb-1.0.dll', 'Background.png')

# Schluessel = FIT "compatible" ohne "inmusic,". sha1 = Update.img der offiziellen 2.7-Firmware.
MODELS = {
    'hg04': dict(key='mx5', device='MX5', sha1='82b5639ceaba94d3c07b8880694d5de2e21b9f43',
                 recovery='mantener los footswitches 1 y 2 al encender',
                 hw='nada de este programa se probo todavia en un MX5 real',
                 url=CDN + 'MX5%20v2.7/Windows%20Updater/HeadRush%20MX5%202.7%20Firmware%20Updater%20-%20Win.exe.zip'),
    'mg01': dict(key='pedalboard', device='Pedalboard', sha1='482b46433688b8364f5f70281741f21841f1ffe5',
                 recovery='mantener los footswitches 1 y 8 al encender',
                 hw='la red USB NCM + consola se probo en una Pedalboard real (Windows 11); el borrado "Volver v3" '
                    'completo como paquete NO se probo en hardware (el borrado a mano si resolvio el arranque)',
                 url=CDN + 'Pedalboard%20v2.7/Windows%20Updater/HeadRush%20Pedalboard%202.7%20Firmware%20Updater%20-%20Win.exe.zip'),
    'hg02': dict(key='gigboard', device='Gigboard', sha1='9c081790b57e749c5f4a5fc64d914c2a04009869',
                 recovery=None,
                 hw='nada de este programa se probo todavia en un Gigboard real',
                 url=CDN + 'Gigboard%20v2.7/Windows%20Updater/HeadRush%20Gigboard%202.7%20Firmware%20Updater%20-%20Win.exe.zip'),
}
BY_KEY = {m['key']: (k, m) for k, m in MODELS.items()}


class Fail(Exception):
    pass


def _print_progress(got, total):
    print('  %3d %%  (%d de %d MB)' % (got * 100 // total, got >> 20, total >> 20), flush=True)


LOG = [lambda text: print(text, flush=True)]
PROGRESS = [_print_progress]


def say(*a):
    LOG[0](' '.join(str(x) for x in a))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


# ------------------------------------------------------------------ Beschaffung
def download(dest, model):
    say('Descargando el updater oficial 2.7 del HeadRush %s desde inMusic ...' % model['device'])
    say('  ' + model['url'])
    tmp = dest + '.part'
    try:
        with urllib.request.urlopen(model['url'], timeout=60) as r, open(tmp, 'wb') as f:
            total = int(r.headers.get('Content-Length') or 0)
            got, last = 0, 0
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                got += len(chunk)
                if total and time.time() - last > 1:
                    last = time.time()
                    PROGRESS[0](got, total)
    except Exception as e:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise Fail('No se pudo descargar (%s). Descarga a mano el updater oficial del %s y elígelo como '
                   '"Mi archivo".' % (e, model['device']))
    os.replace(tmp, dest)
    say('  listo, %d MB' % (os.path.getsize(dest) >> 20))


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
    """Carpeta con Update.img (y, si los hay, los archivos del updater). src: carpeta, .img, .zip o .exe."""
    if os.path.isdir(src):
        if not os.path.exists(os.path.join(src, 'Update.img')):
            raise Fail('No hay Update.img en la carpeta %s' % src)
        return src
    low = src.lower()
    if low.endswith('.img') or os.path.basename(low).startswith('update.img'):
        d = os.path.join(work, 'img')
        os.makedirs(d, exist_ok=True)
        shutil.copy(src, os.path.join(d, 'Update.img'))
        return d
    if low.endswith('.zip'):
        with zipfile.ZipFile(src) as z:
            exes = [n for n in z.namelist() if n.lower().endswith('.exe')]
            if len(exes) != 1:
                raise Fail('Se esperaba un solo .exe en %s y hay %s' % (src, exes))
            z.extract(exes[0], work)
            src = os.path.join(work, exes[0])
    say('Desempaquetando %s ...' % os.path.basename(src))
    archive = os.path.join(work, 'updater.7z')
    open(archive, 'wb').write(sfx_archive(src))
    d = os.path.join(work, 'updater')
    os.makedirs(d)
    extract_7z(archive, d)
    os.remove(archive)
    return d


def model_of(raw):
    _, props = fitpatch.parse(raw)
    _, _, _, off, ln = fitpatch.get(props, '', 'compatible')
    comp = raw[off:off + ln].rstrip(b'\0').decode('ascii', 'replace')
    key = comp.replace('inmusic,', '')
    if key not in MODELS:
        raise Fail('Esta firmware es para "%s". Este programa solo soporta la línea 2.7 de MX5 (hg04), '
                   'Pedalboard (mg01) y Gigboard (hg02).' % comp)
    return key, MODELS[key]


def parse_fit(raw):
    """FIT leer; wie fitpatch.parse, aber toleriert Nullbytes nach den Daten (Gigboard-Image)."""
    try:
        return fitpatch.parse(raw)
    except Exception as e:
        raise Fail('Update.img no es un archivo FIT válido (%s). ¿Es el archivo completo y no una parte?' % e)


# ------------------------------------------------------------------ Optionen
@dataclass
class Options:
    wipe: bool = False                  # "Volver v3": Datenpartition leeren
    db: Optional[str] = None            # evil.db fuer die Wiederherstellung (nur mit wipe)
    net: Optional[str] = None           # None | 'ncm' | 'rndis' | 'ecm'  (Diagnose)
    no_evil: Optional[bool] = None      # None: bei net an (Rettungsmodus), sonst aus

    def resolved_noevil(self):
        return bool(self.net) if self.no_evil is None else self.no_evil


def check_db(path):
    """evil.db auf dem PC pruefen. Gibt (ok, Meldung) zurueck."""
    try:
        size = os.path.getsize(path)
        con = sqlite3.connect('file:%s?mode=ro' % path.replace('\\', '/'), uri=True)
        try:
            if con.execute('pragma integrity_check').fetchone()[0] != 'ok':
                return False, 'la base no pasa integrity_check (está dañada)'
            tables = {r[0] for r in con.execute("select name from sqlite_master where type='table'")}
            need = {'rigs', 'blocks', 'settings'}
            if not need <= tables:
                return False, 'no parece una evil.db de Evil (faltan tablas: %s)' % ', '.join(sorted(need - tables))
            n = con.execute('select count(*) from rigs').fetchone()[0]
        finally:
            con.close()
    except sqlite3.Error as e:
        return False, 'no se pudo abrir como base SQLite (%s)' % e
    return True, 'evil.db correcta (%d rigs, %.1f MB)' % (n, size / 1048576)


def _p(name):
    return open(os.path.join(PAYLOAD, name), 'rb').read()


HOOK_ANCHOR_A = b'evil_path=/media/az01-internal/Evil\n'
HOOK_A = (b'# HR Rescue: modo rescate (Evil no arranca)\n'
          b'[ -e /usr/Evil/rescue/noevil ] && exit 0\n')
HOOK_ANCHOR_B = b'log info "Starting application ..."\n'
HOOK_B = (b'# HR Rescue: restaurar evil.db del paquete (una vez)\n'
          b'[ -x /usr/Evil/Scripts/hr-rescue-restore.sh ] && /usr/Evil/Scripts/hr-rescue-restore.sh\n')
RESCUE_DIR = '/usr/Evil/rescue'
DB_CHUNKS = (8 << 20, 4 << 20, 2 << 20, 1 << 20, 512 << 10, 256 << 10, 128 << 10)


def split_db(fs, data):
    """La evil.db se guarda en trozos (cada uno en un tramo contiguo libre del rootfs, porque este escritor
    de ext4 admite como maximo 4 extents por archivo y el espacio libre puede estar fragmentado).
    Devuelve los trozos; simula la asignacion antes de escribir nada."""
    bs = fs.bs
    for size in DB_CHUNKS:
        parts = [data[i:i + size] for i in range(0, len(data), size)] or [b'']
        free = sorted(fs.free_runs(), reverse=True)
        need = sorted(((len(p) + bs - 1) // bs + 1 for p in parts), reverse=True)    # +1: margen
        ok = True
        for n in need:
            for i, r in enumerate(free):
                if r >= n:
                    free[i] = r - n
                    free.sort(reverse=True)
                    break
            else:
                ok = False
                break
        if ok:
            return parts
    total = sum(fs.free_runs()) * bs
    raise Fail('El sistema de archivos del firmware no tiene espacio libre suficiente para incluir la evil.db '
               '(%.1f MB; libres en total %.1f MB, demasiado fragmentados). Genera el paquete sin restaurar '
               'la evil.db.' % (len(data) / 1048576, total / 1048576))
EVIL_WANTS = '/etc/systemd/system/multi-user.target.wants/evil.service'


def plan(opts, pid, runevil, db_bytes):
    """Was in das rootfs geschrieben wird: (Dateien {Pfad: (bytes, mode)}, Links [(Pfad, Ziel)])."""
    if not (opts.wipe or opts.net):
        raise Fail('Elige al menos una opción (Volver v3 y/o red de diagnóstico).')
    files = {RESCUE_DIR + '/ID': (pid.encode() + b'\n', 0o100644)}
    links, unlinks = [], []
    new_runevil = runevil
    if runevil.count(HOOK_ANCHOR_A) != 1 or runevil.count(HOOK_ANCHOR_B) != 1:
        raise Fail('El script runevil de este firmware no tiene el formato esperado de la 2.7 oficial '
                   '(¿es una firmware 5.x/Prime o ya está modificada de otra forma?). No se cambió nada.')
    if b'hr-rescue' in runevil or b'/usr/Evil/rescue' in runevil:
        raise Fail('Este Update.img ya contiene un parche de HR Rescue. Usa el firmware original.')
    new_runevil = new_runevil.replace(HOOK_ANCHOR_A, HOOK_ANCHOR_A + HOOK_A)
    new_runevil = new_runevil.replace(HOOK_ANCHOR_B, HOOK_B + HOOK_ANCHOR_B)
    files['/usr/Evil/Scripts/runevil'] = (new_runevil, 0o100755)
    if opts.wipe:
        files[RESCUE_DIR + '/wipe'] = (b'1\n', 0o100644)
        files['/usr/Evil/Scripts/hr-rescue-wipe.sh'] = (_p('hr-rescue-wipe.sh'), 0o100755)
        files['/usr/Evil/Scripts/hr-rescue-restore.sh'] = (_p('hr-rescue-restore.sh'), 0o100755)
        files['/etc/systemd/system/hr-rescue-wipe.service'] = (_p('hr-rescue-wipe.service'), 0o100644)
        links.append(('/etc/systemd/system/local-fs.target.wants/hr-rescue-wipe.service', '../hr-rescue-wipe.service'))
    if opts.net:
        if opts.net not in ('ncm', 'rndis', 'ecm'):
            raise Fail('Modo de red desconocido: %s' % opts.net)
        files[RESCUE_DIR + '/netmode'] = (opts.net.encode() + b'\n', 0o100644)
        files['/usr/Evil/Scripts/hr-rescue-net.sh'] = (_p('hr-rescue-net.sh'), 0o100755)
        files['/etc/systemd/system/hr-rescue-net.service'] = (_p('hr-rescue-net.service'), 0o100644)
        links.append(('/etc/systemd/system/multi-user.target.wants/hr-rescue-net.service', '../hr-rescue-net.service'))
    if opts.resolved_noevil():
        files[RESCUE_DIR + '/noevil'] = (b'1\n', 0o100644)
        unlinks.append(EVIL_WANTS)       # Evil arranca nicht mehr von selbst (zusaetzlich zum Hook in runevil)
    return files, links, unlinks


# ------------------------------------------------------------------ Parchear
def patch(raw, opts):
    """Update.img (bytes) -> (neues Update.img, Plan-Info). Wirft Fail bei jedem Problem."""
    if opts.db and not opts.wipe:
        raise Fail('La evil.db solo se usa con "Volver v3".')
    db_bytes = None
    if opts.db:
        ok, msg = check_db(opts.db)
        if not ok:
            raise Fail('evil.db rechazada: ' + msg)
        say(msg)
        db_bytes = open(opts.db, 'rb').read()
    if not fitpatch.verify(raw):
        raise Fail('El Update.img de entrada está dañado (suma de control incorrecta).')
    key, model = model_of(raw)
    say('Firmware detectada: HeadRush %s.' % model['device'])
    say('Descomprimiendo el sistema de archivos ...')
    base_img = lzma.decompress(fitpatch.extract(raw, 'rootfs'))
    fs = Ext4X(base_img)
    try:
        fs.check()
    except Ext4Error as e:
        raise Fail('Sistema de archivos no apto: %s' % e)
    pid = 'hrr-%s-%s' % (time.strftime('%Y%m%d%H%M%S', time.gmtime()), hashlib.sha1(raw).hexdigest()[:6])
    try:
        runevil = fs.cat('/usr/Evil/Scripts/runevil')
    except FileNotFoundError:
        raise Fail('El firmware no tiene /usr/Evil/Scripts/runevil: no es una firmware HeadRush 2.7.')
    files, links, unlinks = plan(opts, pid, runevil, db_bytes)
    for u in unlinks:
        if not fs.exists(u):
            raise Fail('No existe %s: el firmware no arranca Evil como la 2.7 oficial.' % u)
    for need in ('/etc/systemd/system/local-fs.target.wants', '/etc/systemd/system/multi-user.target.wants',
                 '/usr/Evil/Scripts'):
        if not fs.exists(need):
            raise Fail('Falta %s en el firmware: no es la estructura esperada.' % need)
    if fs.exists(RESCUE_DIR):
        raise Fail('Este Update.img ya contiene un parche de HR Rescue. Usa el firmware original.')
    say('Escribiendo %d archivos y %d enlaces%s ...' % (len(files), len(links),
                                                    ' (y desactivando el arranque automático de Evil)' if unlinks else ''))
    try:
        fs.mkdir(RESCUE_DIR)
        for target, (data, mode) in files.items():
            fs.write_file(target, data, mode)
        for path, dest in links:
            fs.symlink(path, dest)
        for path in unlinks:
            fs.unlink(path)
        if db_bytes is not None:
            packed = lzma.compress(db_bytes, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC32, preset=6)
            parts = split_db(fs, packed)
            say('Incluyendo la evil.db (%.1f MB comprimida a %.2f MB) en %d trozos ...' % (
                len(db_bytes) / 1048576, len(packed) / 1048576, len(parts)))
            for i, part in enumerate(parts):
                fs.write_file('%s/evil.db.%03d' % (RESCUE_DIR, i), part, 0o100644)
                files['%s/evil.db.%03d' % (RESCUE_DIR, i)] = (part, 0o100644)
            digest = hashlib.sha256(db_bytes).hexdigest().encode() + b'\n'
            fs.write_file(RESCUE_DIR + '/evil.db.sha256', digest, 0o100644)
            files[RESCUE_DIR + '/evil.db.sha256'] = (digest, 0o100644)
    except Ext4Error as e:
        raise Fail('No se pudo escribir en el sistema de archivos del firmware: %s' % e)
    new_img = fs.finish()
    say('Comprimiendo (puede tardar uno o dos minutos) ...')
    xz = xzblocks.compress(new_img)
    if lzma.decompress(xz) != new_img:
        raise Fail('Falló la comprobación de la compresión.')
    new = fitpatch.replace_image(raw, 'rootfs', xz)
    info = dict(pid=pid, model=key, db=db_bytes, files=files, links=links, unlinks=unlinks, base_img=base_img, new_img=new_img, opts=opts)
    return new, info


# ------------------------------------------------------------------ Pruefen
def _manifest(fs, label):
    """{Pfad: (Typ, Modus, uid, Groesse, sha1 oder Ziel)} des ganzen Dateisystems."""
    say('  leyendo el árbol de archivos (%s) ...' % label)
    out = {}
    for path, n, ft in fs.walk('/'):
        ino = fs.inode(n)
        mode, uid = struct.unpack_from('<HH', ino, 0)
        t = mode & 0xF000
        if t == 0x8000:
            data = fs.read(n)[1]
            out[path] = ('f', mode, uid, len(data), hashlib.sha1(data).hexdigest())
        elif t == 0xA000:
            out[path] = ('l', mode, uid, 0, fs.read(n)[1].decode('utf-8', 'replace'))
        elif t == 0x4000:
            out[path] = ('d', mode, uid, 0, '')
        else:
            out[path] = ('o', mode, uid, 0, '')
    return out


class Report:
    def __init__(self):
        self.lines, self.errors = [], 0

    def ok(self, t):
        self.lines.append('[OK]    ' + t)

    def info(self, t):
        self.lines.append('[INFO]  ' + t)

    def warn(self, t):
        self.lines.append('[AVISO] ' + t)

    def bad(self, t):
        self.errors += 1
        self.lines.append('[ERROR] ' + t)

    @property
    def valid(self):
        return self.errors == 0

    def text(self):
        return '\n'.join(self.lines) + '\n' + ('\nRESULTADO: ARCHIVO VÁLIDO\n' if self.valid else
                                                '\nRESULTADO: ARCHIVO NO VÁLIDO (%d errores). NO LO INSTALES.\n' % self.errors)


def validate(raw, info=None, base_raw=None, deep=True):
    """Pruebas sobre un Update.img.
    - siempre: estructura FIT, hashes de todas las imágenes, tamaño total, rootfs xz íntegro, ext4 con
      sumas de control correctas, compatible, scripts clave;
    - si contiene un parche de HR Rescue (o se pasa 'info'): que cada archivo escrito esté idéntico, los
      enlaces, el hook en runevil, y la evil.db embebida;
    - si se pasa base_raw (el original) y deep: que SOLO cambien las rutas previstas respecto al original."""
    rep = Report()
    rep.info('HR Rescue %s - validación de Update.img (%.1f MB, sha256 %s)' % (
        VERSION, len(raw) / 1048576, hashlib.sha256(raw).hexdigest()))
    try:
        hdr, props = fitpatch.parse(raw)
    except Exception as e:
        rep.bad('Estructura FIT ilegible: %s' % e)
        return rep
    if struct.unpack('>I', raw[4:8])[0] != len(raw):
        rep.bad('El tamaño del FIT (%d) no coincide con el del archivo (%d): ¿incompleto o con datos de más?'
                % (struct.unpack('>I', raw[4:8])[0], len(raw)))
    else:
        rep.ok('Tamaño total coherente con la cabecera')
    imgs = [p for p in props if p[1] == 'data' and p[0].startswith('/images/')]
    for (path, _, _, doff, dlen) in imgs:
        try:
            _, _, _, hoff, _ = fitpatch.get(props, path + '/hash', 'value')
            good = hashlib.sha1(raw[doff:doff + dlen]).digest() == raw[hoff:hoff + 20]
        except AssertionError:
            good = False
        (rep.ok if good else rep.bad)('Imagen %s (%d bytes): sha1 %s' % (path.split('/')[-1], dlen, 'correcto' if good else 'INCORRECTO'))
    names = {p[0].split('/')[-1] for p in imgs}
    for need in ('rootfs',):
        if need not in names:
            rep.bad('Falta la imagen %s' % need)
    try:
        key, model = model_of(raw)
        rep.ok('Modelo: HeadRush %s (compatible inmusic,%s)' % (model['device'], key))
        if hashlib.sha1(raw).hexdigest() == model['sha1']:
            rep.info('Es exactamente el firmware oficial 2.7 sin cambios.')
    except Fail as e:
        rep.bad(str(e))
        return rep
    try:
        xz = fitpatch.extract(raw, 'rootfs')
        img = lzma.decompress(xz)
        rep.ok('rootfs: flujo xz íntegro (%d MB descomprimido)' % (len(img) >> 20))
    except Exception as e:
        rep.bad('rootfs: no se puede descomprimir (%s)' % e)
        return rep
    try:
        fs = Ext4X(img)
        fs.check()
        rep.ok('rootfs: ext4 válido, sumas de control de superbloque y grupos correctas')
    except Exception as e:
        rep.bad('rootfs: sistema de archivos inválido (%s)' % e)
        return rep
    try:
        for need in ('/usr/Evil/Evil', '/usr/Evil/Scripts/runevil', '/usr/Evil/Scripts/evil', '/etc/systemd/system/evil.service',
                     '/etc/systemd/system/etc.mount', '/etc/systemd/system/var.mount', '/boot'):
            if fs.exists(need):
                rep.ok('Existe ' + need)
            else:
                rep.bad('Falta ' + need)
    except Ext4Error as e:
        rep.bad('Lectura del rootfs falló: %s' % e)
        return rep
    # --- Parche de HR Rescue
    if fs.exists(RESCUE_DIR + '/ID'):
        pid = fs.cat(RESCUE_DIR + '/ID').decode().strip()
        rep.info('Contiene un parche de HR Rescue, paquete %s' % pid)
        flags = {n: fs.exists(RESCUE_DIR + '/' + f) for n, f in (('wipe', 'wipe'), ('sha', 'evil.db.sha256'), ('netmode', 'netmode'), ('noevil', 'noevil'))}
        rep.info('Opciones: volver v3 (borrado)=%s, evil.db=%s, red=%s, Evil sin arrancar=%s' % (
            flags['wipe'], flags['sha'],
            fs.cat(RESCUE_DIR + '/netmode').decode().strip() if flags['netmode'] else 'no', flags['noevil']))
        rv = fs.cat('/usr/Evil/Scripts/runevil')
        for what, cond in (('hook de rescate al inicio de runevil', rv.count(HOOK_A) == 1 and rv.count(HOOK_ANCHOR_A) == 1),
                           ('hook de restauración antes de iniciar Evil', rv.count(HOOK_B + HOOK_ANCHOR_B) == 1)):
            (rep.ok if cond else rep.bad)('runevil: ' + what)
        expect = {}
        if flags['wipe']:
            expect.update({'/usr/Evil/Scripts/hr-rescue-wipe.sh': ('hr-rescue-wipe.sh', 0o100755),
                           '/usr/Evil/Scripts/hr-rescue-restore.sh': ('hr-rescue-restore.sh', 0o100755),
                           '/etc/systemd/system/hr-rescue-wipe.service': ('hr-rescue-wipe.service', 0o100644)})
        if flags['netmode']:
            expect.update({'/usr/Evil/Scripts/hr-rescue-net.sh': ('hr-rescue-net.sh', 0o100755),
                           '/etc/systemd/system/hr-rescue-net.service': ('hr-rescue-net.service', 0o100644)})
        for target, (pname, mode) in expect.items():
            try:
                ino = fs.lookup(target)
                m, data = fs.read(ino)
                good = data == _p(pname) and m == mode
                (rep.ok if good else rep.bad)('%s idéntico al original del programa, modo %o' % (target, m & 0o7777))
            except FileNotFoundError:
                rep.bad('Falta %s' % target)
        for path, dest in (('/etc/systemd/system/local-fs.target.wants/hr-rescue-wipe.service', '../hr-rescue-wipe.service') if flags['wipe'] else (None, None),
                           ('/etc/systemd/system/multi-user.target.wants/hr-rescue-net.service', '../hr-rescue-net.service') if flags['netmode'] else (None, None)):
            if not path:
                continue
            try:
                m, tgt = fs.read(fs.lookup(path))
                good = (m & 0xF000) == 0xA000 and tgt.decode() == dest and fs.exists('/etc/systemd/system/' + dest[3:])
                (rep.ok if good else rep.bad)('Enlace de activación %s -> %s' % (path.split('/')[-1], dest))
            except FileNotFoundError:
                rep.bad('Falta el enlace %s' % path)
        if flags['noevil']:
            (rep.bad if fs.exists(EVIL_WANTS) else rep.ok)('Evil no arranca solo (enlace de evil.service %s)' % ('presente' if fs.exists(EVIL_WANTS) else 'retirado'))
        elif not fs.exists(EVIL_WANTS):
            rep.bad('Falta el enlace que arranca Evil (%s) sin que el paquete lo pida' % EVIL_WANTS)
        for sh in ('hr-rescue-wipe.sh', 'hr-rescue-restore.sh', 'hr-rescue-net.sh'):
            p = '/usr/Evil/Scripts/' + sh
            if fs.exists(p):
                import subprocess
                if shutil.which('sh') and os.name != 'nt':
                    r = subprocess.run(['sh', '-n'], input=fs.cat(p), capture_output=True)
                    (rep.ok if r.returncode == 0 else rep.bad)('Sintaxis de %s (sh -n)' % sh)
        if flags['sha']:
            parts = []
            i = 0
            while fs.exists('%s/evil.db.%03d' % (RESCUE_DIR, i)):
                parts.append(fs.cat('%s/evil.db.%03d' % (RESCUE_DIR, i)))
                i += 1
            try:
                data = lzma.decompress(b''.join(parts))
            except lzma.LZMAError as e:
                rep.bad('evil.db embebida: flujo xz dañado (%s)' % e)
                data = b''
            want = fs.cat(RESCUE_DIR + '/evil.db.sha256').decode().strip()
            good = hashlib.sha256(data).hexdigest() == want and len(parts) > 0
            (rep.ok if good else rep.bad)('evil.db embebida: %d trozos xz, sha256 %s' % (len(parts), 'coincide con el guardado' if good else 'NO COINCIDE'))
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
            tmp.write(data)
            tmp.close()
            try:
                good, msg = check_db(tmp.name)
            finally:
                os.remove(tmp.name)
            (rep.ok if good else rep.bad)('evil.db embebida: ' + msg)
            if info and info.get('db') is not None:
                same = info['db'] == data
                (rep.ok if same else rep.bad)('evil.db embebida idéntica a la elegida (sha256 %s)' % hashlib.sha256(data).hexdigest()[:16])
    else:
        rep.info('No contiene el parche de HR Rescue (firmware sin modificar o de otro origen).')
    # --- Vergleich mit dem Original
    if base_raw is not None:
        for im in ('splash', 'recoverysplash'):
            try:
                same = fitpatch.extract(raw, im) == fitpatch.extract(base_raw, im)
                (rep.ok if same else rep.bad)('Imagen %s sin cambios respecto al original' % im)
            except Exception:
                rep.warn('No se pudo comparar la imagen %s' % im)
        if deep and info:
            base_fs = Ext4X(info['base_img'])
            mb, mn = _manifest(base_fs, 'original'), _manifest(fs, 'resultado')
            planned = set(info['files']) | {RESCUE_DIR} | {l[0] for l in info['links']} | set(info.get('unlinks', []))
            changed = {p for p in set(mb) | set(mn) if mb.get(p) != mn.get(p)}
            extra = changed - planned
            missing = planned - changed - {p for p in planned if p in mb and mb[p] == mn.get(p)}
            if extra:
                rep.bad('Cambió algo fuera de lo previsto (%d rutas), p. ej.: %s' % (len(extra), ', '.join(sorted(extra)[:5])))
            else:
                rep.ok('Respecto al original solo cambian las %d rutas previstas (de %d archivos comparados)' % (len(changed), len(mn)))
            gone = set(mb) - set(mn) - set(info.get('unlinks', []))
            if gone:
                rep.bad('Desaparecieron %d rutas del original, p. ej.: %s' % (len(gone), ', '.join(sorted(gone)[:5])))
            else:
                rep.ok('No se perdió ninguna ruta del original')
    # --- e2fsck, si existe
    if shutil.which('e2fsck') and os.name != 'nt':
        import subprocess
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.ext4')
        tmp.write(img)
        tmp.close()
        try:
            r = subprocess.run(['e2fsck', '-fn', tmp.name], capture_output=True, text=True)
        finally:
            os.remove(tmp.name)
        (rep.ok if r.returncode == 0 else rep.bad)('e2fsck -fn: %s' % ('sin errores' if r.returncode == 0 else 'código %d' % r.returncode))
    else:
        rep.info('e2fsck no disponible en este equipo: se omite (las comprobaciones propias de ext4 sí se hicieron).')
    return rep


# ------------------------------------------------------------------ Gesamtablauf
def config_json(device, original=None, label='Rescate'):
    title = 'HR Rescue %s' % VERSION
    if original:
        try:
            cfg = json.loads(original)
            cfg['config']['appName'] = 'HeadRush %s v2.7 + %s (no oficial)' % (device, title)
            cfg['config']['startButtonText'] = 'Instalar %s' % label
            return json.dumps(cfg, indent=4, ensure_ascii=False) + '\n'
        except (ValueError, KeyError, TypeError):
            pass
    cfg = {"config": {
        "appName": "HeadRush %s v2.7 + %s (no oficial)" % (device, title),
        "startButtonText": "Instalar %s" % label,
        "deviceName": "HeadRush %s" % device,
        "notConnectedTitle": "HEADRUSH %s IS NOT DETECTED" % device.upper(),
        "notConnectedSubtitle": "Put the HeadRush %s into firmware update mode and connect it to this computer via USB" % device,
        "notConnectedDescription": "To put the HeadRush %s into firmware update mode, go to the global settings page, "
                                   "tap the more actions button, and tap firmware update. " % device,
        "notPoweredTitle": "HEADRUSH %s IS NOT PLUGGED IN" % device.upper(),
        "notPoweredSubtitle": "Please connect the power supply and retry",
        "doNotSwitchOff": "Do not power off or disconnect the HeadRush %s" % device,
        "startButtonY": 0.75, "startButtonWidth": 0.6, "startButtonHeight": 0.07,
        "allowUpdateOnBattery": True, "forceUpdate": False}}
    return json.dumps(cfg, indent=4, ensure_ascii=False) + '\n'


def readme(model, opts, pid, out_name):
    d = model['device']
    L = ['HR RESCUE %s - %s - paquete %s' % (VERSION, d, pid), '',
         'Programa no oficial. Hecho a partir de la firmware 2.7 original / del archivo que elegiste, en tu propio PC.', '',
         'QUÉ HACE ESTE PAQUETE']
    if opts.wipe:
        L += ['- VOLVER v3: en el PRIMER arranque borra TODO el contenido de la partición de datos (presets, base de datos,',
              '  disco USB interno usb.img, restos de la 5.x). IRREVERSIBLE. Se ejecuta muy temprano, antes de montar /etc y /var,',
              '  y borra de verdad (no mueve), así que funciona aunque la partición esté llena.',
              ('- Después el sistema hace su primer arranque limpio y se instala TU evil.db (%s).' % 'elegida' if opts.db else
               '- Después el sistema hace su primer arranque limpio con la base de datos de fábrica.')]
    if opts.net:
        L += ['- RED DE DIAGNÓSTICO (%s): la pedalera crea una red USB 192.168.7.1/24 y una consola de root SIN contraseña' % opts.net.upper(),
              '  en el puerto 2323 (solo por el cable USB). NO hay SSH: la firmware 2.7 no trae sshd.']
    if opts.resolved_noevil():
        L += ['- MODO RESCATE: Evil NO arranca. La pantalla se queda en el logo y es lo normal.',
              '  Para volver al uso normal hay que instalar otra firmware sin esta opción.']
    L += ['', 'INSTALACIÓN',
          '1. Conecta la %s a la corriente y al USB del PC.' % d,
          ('2. Ponla en modo recuperación: %s (o Ajustes globales > ... > Actualizar firmware).' % model['recovery']) if model['recovery'] else
          '2. Ponla en modo actualización: Ajustes globales > ... > Actualizar firmware. (El Gigboard NO tiene modo recuperación con pedales.)',
          '3. Ejecuta FirmwareUpdater.exe de esta carpeta y pulsa el botón de instalar. No desconectes hasta que termine.']
    if opts.wipe:
        L += ['4. Primer arranque: espera 2-3 minutos. Si todo va bien, haz un reseteo de fábrica desde la pedalera si algo se ve raro.']
    if opts.net:
        L += ['', 'USAR LA CONSOLA DE DIAGNÓSTICO',
              '1. Con la pedalera encendida y conectada, espera 1 minuto.',
              '2. En el adaptador de red nuevo del PC pon IP fija 192.168.7.2, máscara 255.255.255.0, sin puerta de enlace ni DNS.',
              '   Modos: RNDIS = Windows 10, NCM = Windows 11, ECM = macOS.',
              '3. ping 192.168.7.1',
              '4. python -m hrrescue console            (consola interactiva)',
              '   python -m hrrescue console -f comandos.txt > salida.txt',
              '   o en la app: botón "Consola de diagnóstico".',
              '5. Antes de compartir una salida, quita cualquier línea con "serial" (el log del kernel puede incluir el',
              '   número de serie en la línea de arranque).']
    L += ['', 'LÍMITES / LO QUE NO SE PROBÓ', '- ' + model['hw'][0].upper() + model['hw'][1:] + '.',
          '- Si el cuelgue ocurre antes de systemd o del USB, esta herramienta no puede ayudar.',
          '- Los pasos de borrado y restauración se probaron solo en simulación (scripts con busybox ARM bajo qemu).',
          '', 'VALIDACIÓN: ver VALIDACION.txt en esta carpeta.']
    return '\n'.join(L) + '\n'


def build(src=None, model_key=None, opts=None, out_parent=None, base_dir=None, gui_confirm=None):
    """Ablauf: Quelle -> patchen -> pruefen -> Ausgabeordner. Gibt (Ordner, Report, Modell) zurueck.
    src None = offiziellen Updater von inMusic laden (model_key noetig)."""
    opts = opts or Options()
    base_dir = base_dir or os.getcwd()
    want = BY_KEY[model_key][1] if model_key else None
    work = tempfile.mkdtemp(prefix='hrrescue_')
    try:
        if not src:
            if not want:
                raise Fail('Elige el modelo para descargar el firmware oficial.')
            src = os.path.join(base_dir, 'HeadRush_%s_2.7_Updater.zip' % want['device'])
            if os.path.exists(src):
                say('Se usa el archivo ya descargado %s' % os.path.basename(src))
            else:
                download(src, want)
        if not os.path.exists(src):
            raise Fail('No existe: %s' % src)
        folder = unpack(os.path.abspath(src), work)
        raw = open(os.path.join(folder, 'Update.img'), 'rb').read()
        pre = validate(raw, deep=False)
        if not pre.valid:
            raise Fail('El Update.img de entrada no es válido:\n' + pre.text())
        key, found = model_of(raw)
        if want and found['key'] != want['key']:
            raise Fail('Este firmware es del HeadRush %s, no del %s.' % (found['device'], want['device']))
        if hashlib.sha1(raw).hexdigest() == found['sha1']:
            say('Es el firmware 2.7 oficial del HeadRush %s.' % found['device'])
        else:
            say('El Update.img no es el 2.7 oficial sin cambios (puede ser Forge u otro custom): se parchea igualmente.')
        new, info = patch(raw, opts)
        say('Comprobando el archivo generado ...')
        rep = validate(new, info=info, base_raw=raw, deep=True)
        name = 'HR_Rescue_%s_%s_%s' % (VERSION, found['device'], info['pid'][4:])
        out = os.path.join(out_parent or base_dir, name)
        os.makedirs(out, exist_ok=True)
        open(os.path.join(out, 'Update.img'), 'wb').write(new)
        # Gegenprobe: die geschriebene Datei noch einmal von der Platte lesen
        on_disk = open(os.path.join(out, 'Update.img'), 'rb').read()
        if on_disk != new:
            rep.bad('El archivo escrito en disco no coincide con el generado')
        orig = os.path.join(folder, 'Config.json')
        orig = open(orig, encoding='utf-8-sig').read() if os.path.exists(orig) else None
        open(os.path.join(out, 'Config.json'), 'w', encoding='utf-8', newline='\n').write(config_json(found['device'], orig))
        missing = []
        for fn in UPDATER_FILES:
            p = os.path.join(folder, fn)
            if os.path.exists(p):
                shutil.copy(p, os.path.join(out, fn))
            else:
                missing.append(fn)
        if missing:
            rep.warn('Faltan archivos del updater (%s): copia FirmwareUpdater.exe, libusb-1.0.dll y Background.png '
                     'del updater oficial a esta carpeta, o elige el .zip/.exe oficial como origen.' % ', '.join(missing))
        sums = 'sha256 %s  Update.img\n' % hashlib.sha256(new).hexdigest()
        open(os.path.join(out, 'VALIDACION.txt'), 'w', encoding='utf-8').write(rep.text() + '\n' + sums)
        open(os.path.join(out, 'LEEME.txt'), 'w', encoding='utf-8').write(readme(found, opts, info['pid'], name))
        return out, rep, found
    finally:
        shutil.rmtree(work, ignore_errors=True)
