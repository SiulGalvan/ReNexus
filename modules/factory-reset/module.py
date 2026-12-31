import os, uuid


def _p(n):
    return open(os.path.join(DIR, 'payload', n), 'rb').read()


def apply(ctx):
    r = ctx.rootfs
    script = _p('renexus-reset')
    assert script.count(b'ID=@ID@') == 1
    r.write('/usr/sbin/renexus-reset', script.replace(b'ID=@ID@', b'ID=' + uuid.uuid4().hex.encode(), 1), 0o100755)
    r.write('/etc/systemd/system/renexus-reset.service', _p('renexus-reset.service'), 0o100644)
    r.symlink('/etc/systemd/system/local-fs.target.wants/renexus-reset.service', '../renexus-reset.service')
