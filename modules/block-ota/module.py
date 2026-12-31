HOST = b'autoupdate.headrushfx.com'   # Evil consulta http://autoupdate.headrushfx.com/headrush.xml


def apply(ctx):
    hosts = ctx.rootfs.read('/etc/hosts')
    if HOST in hosts:
        return
    if not hosts.endswith(b'\n'):
        hosts += b'\n'
    hosts += b'127.0.0.1\t' + HOST + b'\n::1\t\t' + HOST + b'\n'
    ctx.rootfs.write('/etc/hosts', hosts, 0o100644, replace=True)
