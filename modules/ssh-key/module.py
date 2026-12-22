def apply(ctx):
    key = (ctx.params.get('ssh_pubkey') or '').strip()
    if not key:
        return                                      # sin clave: el módulo no hace nada
    if not key.startswith(('ssh-ed25519 ', 'ssh-rsa ', 'ecdsa-sha2-')):
        raise ValueError('ssh_pubkey no parece una clave PÚBLICA de OpenSSH (debe empezar con ssh-ed25519, ssh-rsa o ecdsa-sha2-). Nunca uses la clave privada.')
    if 'PRIVATE KEY' in key:
        raise ValueError('Eso es una clave privada. Aporta solo la pública (.pub).')
    r = ctx.rootfs
    cur = r.read('/root/.ssh/authorized_keys') if r.exists('/root/.ssh/authorized_keys') else b''
    if cur and not cur.endswith(b'\n'):
        cur += b'\n'
    r.write('/root/.ssh/authorized_keys', cur + key.encode() + b'\n', 0o100644)
