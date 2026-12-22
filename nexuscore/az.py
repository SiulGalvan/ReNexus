"""Contenedor 'AZ0x' del Update.img oficial de la Flex Prime: tabla de partes PART con sha256."""
import hashlib, struct


class AzError(Exception):
    pass


def parts(raw):
    """[(indice_en_tabla, offset, tamaño, sha256_hex)] en el orden de la tabla."""
    if raw[:4] != b'AZ0x':
        raise AzError('No es un Update.img de la Flex Prime (falta la cabecera AZ0x).')
    out, i = [], 0
    while True:
        i = raw.find(b'PART', i)
        if i < 0 or i > 4096:
            break
        ver, off, size, idx = struct.unpack_from('<IQQQ', raw, i + 4)
        out.append((idx, off, size, raw[i + 32:i + 64].hex()))
        i += 4
    if len(out) < 4:
        raise AzError('La tabla de partes está incompleta (%d partes).' % len(out))
    return out


def rootfs_part(raw):
    """Devuelve (bytes_xz, sha256_hex). El rootfs es la última parte de la tabla (splash, updatesplash, kernel, rootfs)."""
    idx, off, size, h = parts(raw)[-1]
    blob = raw[off:off + size]
    if hashlib.sha256(blob).hexdigest() != h:
        raise AzError('La parte rootfs está dañada (sha256 no coincide). ¿Update.img incompleto?')
    if blob[:6] != b'\xfd7zXZ\x00':
        raise AzError('La parte rootfs no es un archivo xz.')
    return blob, h
