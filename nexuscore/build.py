"""Construcción: Update.img Flex Prime 5.2.0 + módulo del núcleo + módulos externos -> Update.img para la MX5."""
import hashlib, importlib.util, json, lzma, os, shutil, struct, sys, time

from . import az, fdt, sfx, core_module, VERSION, API_VERSION
from .engine import Rootfs, Claims, Conflict
from .ext4x import Ext4X
from .vendor import fitpatch

PINS = json.load(open(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'core.json'), encoding='utf-8')) \
    if os.path.exists(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'core.json')) else {}


class BuildError(Exception):
    pass


def say(*a):
    print(*a, flush=True)


class Context:
    def __init__(self, rootfs, template_rootfs, params):
        self.rootfs = rootfs
        self._t = template_rootfs
        self.params = params
        self.inputs = {}

    def template_rootfs(self):
        """Sistema de archivos del MX5 2.7 oficial (solo lectura)."""
        return self._t()


def load_modules(dirs):
    mods = []
    for d in dirs:
        for name in sorted(os.listdir(d)):
            md = os.path.join(d, name)
            mj = os.path.join(md, 'module.json')
            if not os.path.isfile(mj):
                continue
            meta = json.load(open(mj, encoding='utf-8'))
            if meta.get('api') != API_VERSION:
                raise BuildError('El módulo %s usa la API %s y NexusCore %s habla la API %s.' % (meta.get('id'), meta.get('api'), VERSION, API_VERSION))
            spec = importlib.util.spec_from_file_location('nxmod_' + meta['id'].replace('-', '_'), os.path.join(md, 'module.py'))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            mod.DIR = md
            mods.append((meta.get('order', 100), meta['id'], meta, mod))
    mods.sort(key=lambda t: (t[0], t[1]))
    ids = [m[1] for m in mods]
    if len(set(ids)) != len(ids):
        raise BuildError('Hay módulos con el mismo id: %s' % ids)
    return mods


def check_declared(mods):
    """Choques entre lo que los módulos DECLARAN en module.json ('toca'), sin necesitar ninguna imagen."""
    c = Claims()
    for _, mid, meta, _ in mods:
        for t in meta.get('toca', []):
            kind = t['tipo']
            if kind == 'bytes':
                c.add(mid, t['ruta'], 'bytes', int(t['desde'], 0), int(t['hasta'], 0))
            elif kind == 'insert':
                c.add(mid, t['ruta'], 'insert', t['ancla'])
            else:
                c.add(mid, t['ruta'], kind)
    return True


def read_update(path):
    return open(path, 'rb').read()


UPDATER_FILES = ('FirmwareUpdater.exe', 'libusb-1.0.dll')


def make_package(pkg_dir, mx5_img, config, background):
    """Prepara la carpeta del actualizador: ejecutable y libusb del actualizador oficial de la MX5 del usuario
    (si el actualizador se aportó como .exe/carpeta), más el Config.json y la imagen de fondo elegidos.
    Devuelve la lista de avisos."""
    avisos = []
    if config:
        try:
            c = json.load(open(config, encoding='utf-8'))
        except ValueError as e:
            raise BuildError('El Config.json del paquete no es JSON válido: %s' % e)
        if not isinstance(c, dict) or 'config' not in c:
            raise BuildError('El Config.json del paquete no tiene la clave "config".')
    if background and open(background, 'rb').read(8) != b'\x89PNG\r\n\x1a\n':
        raise BuildError('La imagen de fondo del paquete no es un PNG.')
    os.makedirs(pkg_dir, exist_ok=True)
    src = os.path.dirname(mx5_img)
    falta = [f for f in UPDATER_FILES if not os.path.exists(os.path.join(src, f))]
    for f in UPDATER_FILES:
        if f not in falta:
            shutil.copyfile(os.path.join(src, f), os.path.join(pkg_dir, f))
    if falta:
        avisos.append('Faltan %s: el actualizador de la MX5 se aportó como Update.img suelto. Copia esos archivos del actualizador oficial a la carpeta.' % ', '.join(falta))
    if config:
        shutil.copyfile(config, os.path.join(pkg_dir, 'Config.json'))
    if background:
        shutil.copyfile(background, os.path.join(pkg_dir, 'Background.png'))
    return avisos


def build(flex, mx5, out_dir, module_dirs=(), params=None, work=None, now=None, xz_check=True, package=None):
    """package: None (solo Update.img) o {'folder': 'FirmwareUpdater', 'config': ruta, 'background': ruta}."""
    params = params or {}
    own_work = work is None
    work = work or os.path.join(out_dir, '_trabajo')
    os.makedirs(out_dir, exist_ok=True)
    flex_img = sfx.unpack(flex, os.path.join(work, 'flex'))
    mx5_img = sfx.unpack(mx5, os.path.join(work, 'mx5'))
    say('Leyendo el Update.img de la Flex Prime 5.2.0 ...')
    fraw = read_update(flex_img)
    pin = PINS.get('entradas', {})
    blob, part_sha = az.rootfs_part(fraw)
    want = pin.get('flex_prime_5_2_0', {}).get('rootfs_parte_sha256')
    if want and part_sha != want:
        raise BuildError('Este rootfs de la Flex Prime no es el 5.2.0 esperado (sha256 %s…).' % part_sha[:12])
    say('Leyendo el Update.img de la MX5 2.7 ...')
    mraw = read_update(mx5_img)
    m_sha1 = hashlib.sha1(mraw).hexdigest()
    want = pin.get('mx5_2_7', {}).get('update_img_sha1')
    if want and m_sha1 != want:
        raise BuildError('El Update.img de la MX5 no es el 2.7 oficial (sha1 %s…).' % m_sha1[:12])
    if not fitpatch.verify(mraw):
        raise BuildError('El Update.img de la MX5 está dañado.')
    mods = load_modules(module_dirs)
    check_declared(mods)
    say('Módulos: núcleo (core-hg04)' + ''.join(', %s %s' % (m[1], m[2].get('version', '')) for m in mods))
    say('Descomprimiendo el rootfs (unos 500 MB) ...')
    base = lzma.decompress(blob)
    cache = {}

    def template():
        if 't' not in cache:
            cache['t'] = Ext4X(lzma.decompress(fitpatch.extract(mraw, 'rootfs')))
        return cache['t']
    r = Rootfs(base, now=now)
    ctx = Context(r, template, params)
    r.module = core_module.ID
    core_module.apply(ctx)
    for _, mid, meta, mod in mods:
        say('Aplicando %s ...' % mid)
        r.module = mid
        try:
            mod.apply(ctx)
        except Conflict:
            raise
    r.module = 'core'
    img = r.image()
    say('Comprimiendo (xz, tarda unos minutos) ...')
    xz = lzma.compress(img, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC64,
                       filters=[{'id': lzma.FILTER_LZMA2, 'preset': 6 | lzma.PRESET_EXTREME, 'dict_size': 64 << 20}])
    xz += b'\0' * ((-len(xz)) % 4)
    out = fitpatch.replace_image(mraw, 'rootfs', xz)
    if not fitpatch.verify(out):
        raise BuildError('El Update.img resultante no pasa su propia verificación.')
    avisos = []
    pkg_dir = out_dir
    if package:
        pkg_dir = os.path.join(out_dir, package.get('folder') or 'FirmwareUpdater')
        avisos = make_package(pkg_dir, mx5_img, package.get('config'), package.get('background'))
    dst = os.path.join(pkg_dir, 'Update.img')
    open(dst, 'wb').write(out)
    rep = {
        'nexuscore': VERSION, 'api': API_VERSION,
        'entradas': {'flex_rootfs_parte_sha256': part_sha, 'mx5_update_img_sha1': m_sha1},
        'modulos': [{'id': m[1], 'version': m[2].get('version')} for m in mods],
        'operaciones': [list(map(str, x)) for x in r.log],
        'salida': {'Update.img_sha256': hashlib.sha256(out).hexdigest(), 'bytes': len(out), 'carpeta': os.path.basename(pkg_dir) if package else None},
        'avisos': avisos,
    }
    json.dump(rep, open(os.path.join(out_dir, 'construccion.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    if own_work:
        shutil.rmtree(work, ignore_errors=True)      # el actualizador extraído ya no hace falta
    return dst, rep
