import json, os, re, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
NX = os.environ.get('NEXUSCORE_PATH') or os.path.join(os.path.dirname(ROOT), 'nexuscore')
if os.path.isdir(NX):
    sys.path.insert(0, NX)
from renexus import __main__ as R

MODS = os.path.join(ROOT, 'modules')


class T(unittest.TestCase):
    def test_lock_is_satisfied(self):
        R.locate_nexuscore()

    def test_modules_declared_and_loadable(self):
        R.locate_nexuscore()
        from nexuscore import build as B
        mods = B.load_modules([MODS])
        self.assertEqual({m[1] for m in mods}, {'nexusnet', 'diag', 'evil-gates', 'dns-no-dnssec', 'ssh-key'})
        B.check_declared(mods)

    def test_payload_files_exist(self):
        for m in os.listdir(MODS):
            meta = json.load(open(os.path.join(MODS, m, 'module.json'), encoding='utf-8'))
            self.assertEqual(meta['id'], m)
            self.assertTrue(os.path.isfile(os.path.join(MODS, m, 'module.py')))

    def test_evil_patches_have_no_firmware_content(self):
        t = json.load(open(os.path.join(MODS, 'evil-gates', 'patches.json'), encoding='utf-8'))
        self.assertEqual(len(t), 8)
        for p in t:
            self.assertEqual(set(p), {'desde', 'largo', 'sha256_original', 'nuevo_hex'})
            self.assertEqual(len(p['sha256_original']), 64)
            self.assertEqual(len(bytes.fromhex(p['nuevo_hex'])), p['largo'])

    def test_ssh_key_module_rejects_private_and_garbage(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('sk', os.path.join(MODS, 'ssh-key', 'module.py'))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        class C:
            params = {'ssh_pubkey': '-----BEGIN OPENSSH PRIVATE KEY-----'}
            rootfs = None
        with self.assertRaises(ValueError):
            mod.apply(C)
        C.params = {'ssh_pubkey': 'hola'}
        with self.assertRaises(ValueError):
            mod.apply(C)
        C.params = {}
        mod.apply(C)          # sin clave: no hace nada

    def test_repo_has_no_keys_or_serials(self):
        pat = re.compile(r'PRIVATE KEY-----\n|ssh-(ed25519|rsa) AAAA[0-9A-Za-z+/]{40,}')
        for dp, dn, fn in os.walk(ROOT):
            if '.git' in dp.split(os.sep) or '__pycache__' in dp:
                continue
            for f in fn:
                p = os.path.join(dp, f)
                if f.endswith('.py') and 'tests' in dp:
                    continue
                s = open(p, 'rb').read().decode('latin1')
                self.assertIsNone(pat.search(s), p)

    def test_no_binaries_committed(self):
        for dp, dn, fn in os.walk(ROOT):
            if '.git' in dp.split(os.sep) or '__pycache__' in dp:
                continue
            if os.path.basename(dp) == 'assets':
                continue                      # imagen de marca del actualizador (no es firmware)
            for f in fn:
                b = open(os.path.join(dp, f), 'rb').read()
                self.assertNotIn(b'\0', b, f)


    def test_assets_for_updater_folder(self):
        c = json.load(open(os.path.join(ROOT, 'assets', 'Config.json'), encoding='utf-8'))
        self.assertIn('config', c)
        self.assertEqual(open(os.path.join(ROOT, 'assets', 'Background.png'), 'rb').read(8), b'\x89PNG\r\n\x1a\n')


if __name__ == '__main__':
    unittest.main()
