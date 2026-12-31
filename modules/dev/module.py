import json, os


def apply(ctx):
    tabla = json.load(open(os.path.join(DIR, 'patches.json'), encoding='utf-8'))
    parches = [(int(t['desde'], 16), ('sha256', t['sha256_original']), bytes.fromhex(t['nuevo_hex'])) for t in tabla]
    ctx.rootfs.patch_bytes('/usr/Evil/Evil', parches)
