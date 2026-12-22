import hashlib, os

SBIN = ['mx5-backup-evildb', 'mx5-diag-dump', 'mx5-diag-ext', 'mx5-diag-log']
UNITS = ['mx5-backup-evildb.service', 'mx5-diag-ext.service', 'mx5-diag-log.service', 'mx5-diag.service']


def _p(n):
    return open(os.path.join(DIR, 'payload', n), 'rb').read()


def apply(ctx):
    r = ctx.rootfs
    sq = ctx.params.get('sqlite3')                     # ruta al binario que aporta el usuario
    if not sq:
        raise ValueError('El módulo diag necesita el parámetro sqlite3 (ruta al sqlite3 ARM estático).')
    data = open(sq, 'rb').read()
    if hashlib.sha1(data).hexdigest() != 'de835699d712c564a69c135e7cbeefa132c5db2d':
        raise ValueError('El sqlite3 aportado no es el esperado (sha1 distinto).')
    r.write('/usr/bin/sqlite3', data, 0o100755)
    for n in SBIN:
        r.write('/usr/sbin/' + n, _p(n), 0o100755)
    for n in UNITS:
        r.write('/usr/lib/systemd/system/' + n, _p(n), 0o100644)
        r.symlink('/usr/lib/systemd/system/multi-user.target.wants/' + n, '../' + n)
