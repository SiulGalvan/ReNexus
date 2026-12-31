"""Regenera assets/splash_mx5.bgra.xz (la pantalla de arranque) a partir de assets/Splash.png.

Solo hace falta si cambias Splash.png; necesita Pillow (pip install pillow). Uso:  python tools/make_splash.py

El panel de la MX5 es vertical (480x800): la imagen horizontal de 800x480 se gira 90° en sentido horario y se guarda como
framebuffer crudo BGRA, comprimido en xz (CRC64) igual que el splash original del Update.img.
"""
import lzma, os, sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 800, 480


def main(src=None, dst=None):
    src = src or os.path.join(ROOT, 'assets', 'Splash.png')
    dst = dst or os.path.join(ROOT, 'assets', 'splash_mx5.bgra.xz')
    im = Image.alpha_composite(Image.new('RGBA', Image.open(src).size, (0, 0, 0, 255)), Image.open(src).convert('RGBA'))
    k = max(W / im.width, H / im.height)                      # "cover": llena el panel y recorta lo que sobre
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    land = im.crop((x, y, x + W, y + H))
    raw = land.rotate(-90, expand=True).tobytes('raw', 'BGRA')   # 480x800
    xz = lzma.compress(raw, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC64, preset=9 | lzma.PRESET_EXTREME)
    open(dst, 'wb').write(xz + b'\0' * ((-len(xz)) % 4))
    print('%s: %d bytes (%d de framebuffer)' % (dst, len(xz), len(raw)))


if __name__ == '__main__':
    main(*sys.argv[1:3])
