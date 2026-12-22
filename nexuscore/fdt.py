"""Edición mínima de propiedades de un .dtb (sin dtc): reescribe el bloque de estructura conservando
el orden, los nombres y el resto de bytes."""
import struct


def _pad4(b):
    return b + b'\0' * ((-len(b)) % 4)


def set_props(dtb, edits):
    """edits: {('/ruta/nodo','propiedad'): bytes}. La ruta raíz es ''. Falla si alguna no existe."""
    (magic, total, off_struct, off_str, off_rsv, ver, lcv, bootcpu, sz_str, sz_struct) = struct.unpack('>10I', dtb[:40])
    if magic != 0xd00dfeed:
        raise ValueError('No es un dtb')
    strs = dtb[off_str:off_str + sz_str]
    rsv = dtb[off_rsv:off_struct]
    tail = dtb[off_str + sz_str:]
    p, end, path, out, done = off_struct, off_struct + sz_struct, [], bytearray(), set()
    while p < end:
        t = struct.unpack('>I', dtb[p:p + 4])[0]
        p += 4
        if t == 1:
            e = dtb.index(b'\0', p)
            name = dtb[p:e].decode()
            out += struct.pack('>I', 1) + _pad4(dtb[p:e + 1])
            p = (e + 4) & ~3
            path.append(name)
        elif t == 2:
            out += struct.pack('>I', 2)
            path.pop()
        elif t == 3:
            ln, no = struct.unpack('>II', dtb[p:p + 8])
            p += 8
            pname = strs[no:strs.index(b'\0', no)].decode()
            val = dtb[p:p + ln]
            p += (ln + 3) & ~3
            key = ('/'.join(path), pname)
            if key in edits:
                val = edits[key]
                done.add(key)
            out += struct.pack('>III', 3, len(val), no) + _pad4(val)
        elif t == 4:
            out += struct.pack('>I', 4)
        elif t == 9:
            out += struct.pack('>I', 9)
            break
        else:
            raise ValueError('token dtb desconocido %d' % t)
    missing = set(edits) - done
    if missing:
        raise ValueError('Propiedades no encontradas en el dtb: %s' % sorted(missing))
    o_rsv = 40
    o_struct = o_rsv + len(rsv)
    o_str = o_struct + len(out)
    hdr = struct.pack('>10I', 0xd00dfeed, o_str + len(strs) + len(tail), o_struct, o_str, o_rsv, ver, lcv, bootcpu, len(strs), len(out))
    return hdr + rsv + bytes(out) + strs + tail


def canon(dtb):
    """[(ruta, propiedad, valor)] en orden; ignora el relleno entre propiedades (que no tiene significado)."""
    import hashlib
    (magic, total, off_struct, off_str, off_rsv, ver, lcv, bootcpu, sz_str, sz_struct) = struct.unpack('>10I', dtb[:40])
    strs = dtb[off_str:off_str + sz_str]
    p, end, path, out = off_struct, off_struct + sz_struct, [], []
    while p < end:
        t = struct.unpack('>I', dtb[p:p + 4])[0]
        p += 4
        if t == 1:
            e = dtb.index(b'\0', p)
            path.append(dtb[p:e].decode())
            p = (e + 4) & ~3
        elif t == 2:
            path.pop()
        elif t == 3:
            ln, no = struct.unpack('>II', dtb[p:p + 8])
            p += 8
            out.append(('/'.join(path), strs[no:strs.index(b'\0', no)].decode(), bytes(dtb[p:p + ln])))
            p += (ln + 3) & ~3
        elif t == 9:
            break
    return out


def canon_hash(dtb):
    import hashlib
    h = hashlib.sha1()
    for path, name, val in canon(dtb):
        h.update(path.encode() + b'\0' + name.encode() + b'\0' + struct.pack('>I', len(val)) + val)
    return h.hexdigest()
