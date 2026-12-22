"""Módulo 'core-hg04': lo mínimo para que la Flex Prime 5.2.0 arranque en la MX5.
 1. dtb de HG04 = dtb HG12 de la Flex Prime con identidad HG04 y dos periféricos que la MX5 no tiene desactivados
    (SDIO/Wi-Fi dwmmc@ff0d0000 y la consola serie serial@ff180000).
 2. dtbo de la placa az01b y boot.scr tomados tal cual de la MX5 2.7 oficial (el u-boot de la MX5 los busca).
 3. az01-data-mkfs seguro: el original de la Flex formatea la partición de datos; en la MX5 esa partición ya tiene datos.
"""
import os

from . import fdt

ID = 'core-hg04'
HG04_EDITS = {
    ('', 'compatible'): b'inmusic,hg04\0inmusic,az05\0rockchip,rk3288\0',
    ('', 'model'): b'HeadRush Miniboard\0',
    ('', 'inmusic,product-code'): b'HG04\0',
    ('/dwmmc@ff0d0000', 'status'): b'disabled\0',
    ('/serial@ff180000', 'status'): b'disabled\0',
}
PAYLOAD = os.path.join(os.path.dirname(__file__), 'payload')


def apply(ctx):
    r = ctx.rootfs
    hg12 = r.read('/boot/rk3288-az05-hg12.dtb')
    r.write('/boot/rk3288-az05-hg04.dtb', fdt.set_props(hg12, HG04_EDITS), 0o100644)
    t = ctx.template_rootfs()
    for p in ('/boot/rk3288-az01b.dtbo', '/boot/boot.scr.uimg'):
        r.write(p, t.cat(p), 0o100644)
    r.write('/usr/sbin/az01-data-mkfs', open(os.path.join(PAYLOAD, 'az01-data-mkfs'), 'rb').read(), 0o100755, replace=True)
