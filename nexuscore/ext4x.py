"""Erweiterung des mitgelieferten ext4-Moduls (vendor/ext4.py, MIT, TicT4x) um das, was der
Rescue-Patcher zusaetzlich braucht: Verzeichnisse anlegen und kurze symbolische Links anlegen
(damit systemd-Units "aktiviert" werden koennen). Es wird nichts geloescht."""
import struct

from .vendor import ext4
from .vendor.ext4 import Ext4Error, EXTENTS_FL


class Ext4X(ext4.Ext4):
    def _link_count(self, n):
        return struct.unpack_from("<H", self.inode(n), 0x1A)[0]

    def _set_link_count(self, n, v):
        ino = bytearray(self.inode(n))
        struct.pack_into("<H", ino, 0x1A, v)
        self._put_inode(n, ino)

    def mkdir(self, path, mode=0o40755, uid=0, gid=0):
        """Verzeichnis anlegen (nur wenn es noch nicht existiert; der Elternordner muss ein
        lineares Verzeichnis sein). Gibt die Inode-Nummer zurueck."""
        parent, _, name = path.rstrip("/").rpartition("/")
        dir_ino = self.lookup(parent or "/")
        if self.exists(path):
            raise Ext4Error("%s existiert schon" % path)
        n = self._alloc_inode((dir_ino - 1) // self.ipg)
        blk = self._alloc_blocks(1, near=self._dir_blocks(dir_ino)[0][1])[0][0]
        o = blk * self.bs
        self.d[o:o + self.bs] = bytes(self.bs)
        end = self.bs - (12 if self.csum else 0)
        struct.pack_into("<IHBB", self.d, o, n, 12, 1, 2)
        self.d[o + 8:o + 9] = b"."
        struct.pack_into("<IHBB", self.d, o + 12, dir_ino, end - 12, 2, 2)
        self.d[o + 20:o + 22] = b".."
        if self.csum:
            struct.pack_into("<IHBB", self.d, o + self.bs - 12, 0, 12, 0, 0xDE)
        ino = bytearray(self.inode_size)
        struct.pack_into("<H", ino, 0x00, mode)
        struct.pack_into("<H", ino, 0x02, uid & 0xFFFF)
        struct.pack_into("<H", ino, 0x18, gid & 0xFFFF)
        struct.pack_into("<HH", ino, 0x78, uid >> 16, gid >> 16)
        struct.pack_into("<I", ino, 0x04, self.bs)
        struct.pack_into("<I", ino, 0x08, self.now)
        struct.pack_into("<II", ino, 0x0C, self.now, self.now)
        struct.pack_into("<H", ino, 0x1A, 2)
        struct.pack_into("<I", ino, 0x1C, self.bs // 512)
        struct.pack_into("<I", ino, 0x20, EXTENTS_FL)
        self._set_extents(ino, [(0, blk, 1)])
        self._put_inode(n, ino)
        self._dir_csum(n, blk)
        self._add_dirent(dir_ino, name, n, 2)
        self._set_link_count(dir_ino, self._link_count(dir_ino) + 1)
        g = (n - 1) // self.ipg
        self._gd_set(g, 0x10, "H", self._gd_get(g, 0x10, "H") + 1)      # used_dirs
        self._gd_finish(g)
        self._touch_dir(dir_ino)
        return n

    def symlink(self, path, target, uid=0, gid=0):
        """Kurzen symbolischen Link anlegen (Ziel < 60 Byte, im Inode gespeichert)."""
        raw = target.encode("utf-8")
        if len(raw) >= 60:
            raise Ext4Error("Link-Ziel zu lang fuer einen kurzen Link: %s" % target)
        parent, _, name = path.rstrip("/").rpartition("/")
        dir_ino = self.lookup(parent or "/")
        if self.exists(path):
            raise Ext4Error("%s existiert schon" % path)
        n = self._alloc_inode((dir_ino - 1) // self.ipg)
        ino = bytearray(self.inode_size)
        struct.pack_into("<H", ino, 0x00, 0o120777)
        struct.pack_into("<H", ino, 0x02, uid & 0xFFFF)
        struct.pack_into("<H", ino, 0x18, gid & 0xFFFF)
        struct.pack_into("<HH", ino, 0x78, uid >> 16, gid >> 16)
        struct.pack_into("<I", ino, 0x04, len(raw))
        struct.pack_into("<I", ino, 0x08, self.now)
        struct.pack_into("<II", ino, 0x0C, self.now, self.now)
        struct.pack_into("<H", ino, 0x1A, 1)
        ino[0x28:0x28 + len(raw)] = raw
        self._put_inode(n, ino)
        self._add_dirent(dir_ino, name, n, 7)
        self._touch_dir(dir_ino)
        return n

    def free_runs(self):
        """Laengen (in Bloecken) aller zusammenhaengenden freien Abschnitte; schreibt nichts."""
        runs = []
        for g in range(self.groups):
            if self._gd_get(g, 0x12, "H") & ext4.BG_BLOCK_UNINIT:
                continue
            bm, run = self._bitmap(g), 0
            for i in range(self._group_blocks(g)):
                if not (self.d[bm + (i >> 3)] >> (i & 7)) & 1:
                    run += 1
                elif run:
                    runs.append(run)
                    run = 0
            if run:
                runs.append(run)
        return runs

    def walk(self, start="/"):
        """Alle Eintraege unterhalb von start: (Pfad, Inode, Typ-Nummer). Ohne . und .."""
        out, stack = [], [(start.rstrip("/") or "", self.lookup(start))]
        while stack:
            base, d = stack.pop()
            for name, ino, ft in self.listdir(d):
                if name in (".", ".."):
                    continue
                p = base + "/" + name
                out.append((p, ino, ft))
                if ft == 2:
                    stack.append((p, ino))
        return out


def _unlink(self, path):
    """Archivo normal o enlace simbólico eliminar (kein Verzeichnis). Gibt Bloecke und Inode frei."""
    parent, _, name = path.rstrip("/").rpartition("/")
    dir_ino = self.lookup(parent or "/")
    n = self.lookup(path)
    ino = bytearray(self.inode(n))
    mode = struct.unpack_from("<H", ino, 0)[0]
    if (mode & 0xF000) not in (0x8000, 0xA000):
        raise Ext4Error("%s ist weder Datei noch Link" % path)
    raw = name.encode("utf-8")
    found = False
    for lblk, pblk, ln in self._dir_blocks(dir_ino):
        for b in range(pblk, pblk + ln):
            o, p, prev = b * self.bs, 0, None
            end_limit = self.bs - (12 if self.csum else 0)
            while p < end_limit:
                e_ino, rec_len, name_len, e_ft = struct.unpack_from("<IHBB", self.d, o + p)
                if rec_len < 8:
                    raise Ext4Error("Verzeichnisblock %d ist beschaedigt" % b)
                if e_ino == n and self.d[o + p + 8:o + p + 8 + name_len] == raw:
                    if prev is None:
                        struct.pack_into("<I", self.d, o + p, 0)
                    else:
                        pi, pl, pn, pf = struct.unpack_from("<IHBB", self.d, o + prev)
                        struct.pack_into("<H", self.d, o + prev + 4, pl + rec_len)
                    found = True
                    break
                prev, p = p, p + rec_len
            if found:
                self._dir_csum(dir_ino, b)
                break
        if found:
            break
    if not found:
        raise Ext4Error("Eintrag %s nicht im Verzeichnis gefunden" % path)
    links = struct.unpack_from("<H", ino, 0x1A)[0] - 1
    if links > 0:
        struct.pack_into("<H", ino, 0x1A, links)
        self._put_inode(n, ino)
    else:
        flags = struct.unpack_from("<I", ino, 0x20)[0]
        if (mode & 0xF000) == 0x8000 or (struct.unpack_from("<I", ino, 4)[0] >= 60 and flags & EXTENTS_FL):
            runs, meta = self._data_runs(ino)
            for _, pb, ln in runs:
                self._mark_blocks(pb, ln, False)
            for pb in meta:
                self._mark_blocks(pb, 1, False)
        g, i = divmod(n - 1, self.ipg)
        bm = self._bitmap(g, inode=True)
        self.d[bm + (i >> 3)] &= ~(1 << (i & 7)) & 0xFF
        self._gd_set(g, 0x0E, "H", self._gd_get(g, 0x0E, "H") + 1)
        self._sb_add(0x10, 1)
        self._bitmap_csum(g, inode=True)
        self._gd_finish(g)
        o = self._inode_off(n)
        self.d[o:o + self.inode_size] = bytes(self.inode_size)
    self._touch_dir(dir_ino)


Ext4X.unlink = _unlink
