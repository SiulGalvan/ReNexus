import os

HOOK = '/usr/Evil/Scripts/mx5net-usb.sh'


def _p(n):
    return open(os.path.join(DIR, 'payload', n), 'rb').read()


def apply(ctx):
    r = ctx.rootfs
    mode = (ctx.params.get('net_mode') or 'rndis').strip().lower()
    if mode not in ('rndis', 'ecm', 'ncm', 'auto'):
        raise ValueError('net_mode debe ser rndis, ecm, ncm o auto (recibido: %r)' % mode)
    # modo por defecto del paquete: lo pisa cualquier mx5net.mode del disco USB o de /data/Evil
    r.write('/usr/Evil/mx5net.default', (mode + '\n').encode(), 0o100644)
    r.write(HOOK, _p('mx5net-usb.sh'), 0o100755)
    r.write('/usr/Evil/Scripts/mx5net-dhcp.script', _p('mx5net-dhcp.script'), 0o100755)
    r.write('/usr/lib/systemd/system/mx5net.service', _p('mx5net.service'), 0o100644)
    r.symlink('/usr/lib/systemd/system/multi-user.target.wants/mx5net.service', '../mx5net.service')
    r.write('/etc/NetworkManager/conf.d/90-mx5-usbnet.conf', _p('90-mx5-usbnet.conf'), 0o100644)
    # enganches en los scripts USB de Evil (anclas exactas: si el firmware cambia, falla en vez de adivinar)
    r.insert_text('/usr/Evil/Scripts/usb-otg-audio-start.sh', 'modprobe configfs &&\n', HOOK + ' evil-begin audio\n', where='before')
    r.append_text('/usr/Evil/Scripts/usb-otg-audio-stop.sh', HOOK + ' evil-end\n', must_end_with=')\n')
    r.insert_text('/usr/Evil/Scripts/setup-mass-storage.sh', '. /usr/Evil/Scripts/def_vars\n\n', HOOK + ' evil-begin storage\n\n')
    r.append_text('/usr/Evil/Scripts/remove-mass-storage.sh', HOOK + ' evil-end\n', must_end_with='fi\n')
