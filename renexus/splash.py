"""Pantalla de arranque de Renexus: reemplaza la imagen 'splash' del Update.img ya construido.

El splash no está en el rootfs sino en el contenedor de la MX5, por eso no puede ser un módulo: se aplica siempre,
después de la construcción de NexusCore. Es un framebuffer crudo (480x800 BGRA) comprimido en xz.
"""
import hashlib, json, lzma, os


def apply(update_img, splash_xz, out_dir=None, rep=None):
    """Sustituye /images/splash de update_img por splash_xz (assets/splash_mx5.bgra.xz) y actualiza el informe."""
    from nexuscore.vendor import fitpatch
    new = open(splash_xz, 'rb').read()
    raw = open(update_img, 'rb').read()
    want, got = len(lzma.decompress(new)), len(lzma.decompress(fitpatch.extract(raw, 'splash')))
    if want != got:   # otro tamaño de panel o de contenedor: mejor no tocarlo
        raise ValueError('El splash de Renexus (%d bytes) no coincide con el del Update.img (%d bytes).' % (want, got))
    out = fitpatch.replace_image(raw, 'splash', new + b'\0' * ((-len(new)) % 4))
    if not fitpatch.verify(out):
        raise ValueError('El Update.img con el splash nuevo no pasa su propia verificación.')
    open(update_img, 'wb').write(out)
    if rep is not None:
        rep['salida'].update({'Update.img_sha256': hashlib.sha256(out).hexdigest(), 'bytes': len(out)})
        rep['splash'] = {'archivo': os.path.basename(splash_xz), 'sha256': hashlib.sha256(new).hexdigest()}
        if out_dir:
            json.dump(rep, open(os.path.join(out_dir, 'construccion.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    return out
