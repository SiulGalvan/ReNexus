import os


def _p(n):
    return open(os.path.join(DIR, 'payload', n), 'rb').read()


def apply(ctx):
    r = ctx.rootfs
    r.write('/usr/sbin/nexus-time', _p('nexus-time'), 0o100755)
    r.write('/usr/lib/systemd/system/nexus-time.service', _p('nexus-time.service'), 0o100644)
    r.symlink('/usr/lib/systemd/system/multi-user.target.wants/nexus-time.service', '../nexus-time.service')
    r.write('/etc/systemd/timesyncd.conf', _p('timesyncd.conf'), 0o100644, replace=True)
