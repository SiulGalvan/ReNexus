def apply(ctx):
    ctx.rootfs.write('/etc/systemd/resolved.conf', b'[Resolve]\nDNSSEC=no\nDNSOverTLS=no\n', 0o100644, replace=True)
