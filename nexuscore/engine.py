"""Motor: un rootfs ext4 en memoria + registro de lo que cada módulo toca (para detectar choques)."""
import struct

from .ext4x import Ext4X
from .vendor.ext4 import Ext4Error


class Conflict(Exception):
    pass


class Claims:
    """Reclamos de los módulos. Reglas: un archivo completo choca con cualquier otro reclamo sobre la misma ruta;
    rangos de bytes chocan si se solapan; inserciones de texto chocan si usan la misma ancla."""
    def __init__(self):
        self.items = []     # (módulo, ruta, tipo, a, b)

    def add(self, module, path, kind, a=None, b=None):
        for m, p, k, x, y in self.items:
            if p != path:
                continue
            if kind in ('file', 'symlink') or k in ('file', 'symlink'):
                bad = True
            elif kind == 'bytes' and k == 'bytes':
                bad = a < y and x < b
            elif kind == 'insert' and k == 'insert':
                bad = (a == x)
            else:
                bad = True      # mezclar bytes con inserciones de texto sobre el mismo archivo
            if bad:
                raise Conflict('Choque en %s: "%s" (%s) y "%s" (%s) tocan lo mismo.' % (path, m, k, module, kind))
        self.items.append((module, path, kind, a, b))


class Rootfs:
    def __init__(self, raw, claims=None, now=None):
        self.fs = Ext4X(raw)
        self.fs.check()
        if now:
            self.fs.now = now
        self.claims = claims or Claims()
        self.module = 'core'
        self.log = []

    # ---- lectura
    def exists(self, path):
        return self.fs.exists(path)

    def read(self, path):
        return self.fs.cat(path)

    # ---- escritura (todas registran un reclamo)
    def write(self, path, data, mode=0o100644, uid=0, gid=0, replace=None):
        """replace=None: crear o reemplazar; True: debe existir; False: no debe existir."""
        ex = self.fs.exists(path)
        if replace is True and not ex:
            raise Ext4Error('Se esperaba que existiera %s' % path)
        if replace is False and ex:
            raise Ext4Error('Ya existe %s' % path)
        self.claims.add(self.module, path, 'file')
        self.fs.write_file(path, data, mode, uid, gid)
        self.log.append((self.module, 'write', path, len(data)))

    def symlink(self, path, target):
        self.claims.add(self.module, path, 'symlink')
        self.fs.symlink(path, target)
        self.log.append((self.module, 'symlink', path, target))

    def insert_text(self, path, anchor, text, where='after'):
        """Inserta text antes o después de una línea/fragmento ancla que debe aparecer exactamente una vez."""
        data = self.read(path)
        a = anchor.encode() if isinstance(anchor, str) else anchor
        if data.count(a) != 1:
            raise Ext4Error('Ancla no encontrada exactamente una vez en %s: %r (%d veces)' % (path, anchor, data.count(a)))
        self.claims.add(self.module, path, 'insert', a)
        i = data.index(a) + (len(a) if where == 'after' else 0)
        t = text.encode() if isinstance(text, str) else text
        st = self.fs.inode(self.fs.lookup(path))
        mode = struct.unpack_from('<H', st, 0)[0]
        self.fs.write_file(path, data[:i] + t + data[i:], mode)
        self.log.append((self.module, 'insert', path, len(t)))

    def append_text(self, path, text, must_end_with=None):
        data = self.read(path)
        if must_end_with is not None:
            e = must_end_with.encode() if isinstance(must_end_with, str) else must_end_with
            if not data.endswith(e):
                raise Ext4Error('%s no termina como se esperaba (%r)' % (path, e))
        self.claims.add(self.module, path, 'insert', b'<EOF>')
        t = text.encode() if isinstance(text, str) else text
        mode = struct.unpack_from('<H', self.fs.inode(self.fs.lookup(path)), 0)[0]
        self.fs.write_file(path, data + t, mode)
        self.log.append((self.module, 'append', path, len(t)))

    def patch_bytes(self, path, patches):
        """Parches en el lugar (sin mover bloques). patches = [(offset, esperado, nuevo)] con el mismo largo.
        'esperado' puede ser bytes o ('sha256', hex): así el repositorio no guarda contenido del firmware original."""
        import hashlib
        n = self.fs.lookup(path)
        ino = self.fs.inode(n)
        size = self.fs._size(ino)
        runs, _ = self.fs._data_runs(ino)
        bs = self.fs.bs

        def spans(off, ln):
            out = []
            while ln > 0:
                lb, r = divmod(off, bs)
                for l, p, rl in runs:
                    if l <= lb < l + rl:
                        k = min(ln, (l + rl - lb) * bs - r)
                        out.append(((p + lb - l) * bs + r, k))
                        off += k
                        ln -= k
                        break
                else:
                    raise Ext4Error('Desplazamiento fuera del archivo %s' % path)
            return out
        todo = []
        for off, old, new in patches:
            if off + len(new) > size:
                raise Ext4Error('El parche de %s en %#x sale del archivo' % (path, off))
            sp = spans(off, len(new))
            cur = b''.join(bytes(self.fs.d[p:p + k]) for p, k in sp)
            if isinstance(old, tuple):
                ok = hashlib.sha256(cur).hexdigest() == old[1]
            else:
                if len(old) != len(new):
                    raise Ext4Error('El parche de %s en %#x cambia el largo' % (path, off))
                ok = cur == old
            if not ok:
                raise Ext4Error('%s en %#x no tiene el contenido esperado (¿otra versión del firmware?)' % (path, off))
            todo.append((off, sp, new))
        for off, sp, new in todo:       # recién ahora se escribe: si algo falla antes, no se toca nada
            self.claims.add(self.module, path, 'bytes', off, off + len(new))
            d = 0
            for p, k in sp:
                self.fs.d[p:p + k] = new[d:d + k]
                d += k
            self.log.append((self.module, 'bytes', path, hex(off)))

    def image(self):
        return self.fs.finish()
