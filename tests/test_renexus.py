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
        self.assertEqual({m[1] for m in mods}, {'nexusnet', 'diag', 'timesync', 'evil-gates', 'dev', 'dns-no-dnssec', 'ssh-key', 'factory-reset', 'block-ota'})
        B.check_declared(mods)

    def test_payload_files_exist(self):
        for m in os.listdir(MODS):
            meta = json.load(open(os.path.join(MODS, m, 'module.json'), encoding='utf-8'))
            self.assertEqual(meta['id'], m)
            self.assertTrue(os.path.isfile(os.path.join(MODS, m, 'module.py')))

    def test_evil_patches_have_no_firmware_content(self):
        t = json.load(open(os.path.join(MODS, 'evil-gates', 'patches.json'), encoding='utf-8'))
        t += json.load(open(os.path.join(MODS, 'dev', 'patches.json'), encoding='utf-8'))   # evil-gates 0.8.1 = evil-gates + dev
        self.assertEqual(len(t), 8)
        self.assertEqual(len({p['desde'] for p in t}), 8)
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

    def test_factory_reset_script_wipes_once(self):
        import subprocess, tempfile
        script = open(os.path.join(MODS, 'factory-reset', 'payload', 'renexus-reset'), 'rb').read()
        self.assertEqual(script.count(b'ID=@ID@'), 1)
        with tempfile.TemporaryDirectory() as d:
            sh, data = os.path.join(d, 'rr.sh'), os.path.join(d, 'data')
            open(sh, 'wb').write(script.replace(b'ID=@ID@', b'ID=abc123'))
            for sub in ('lost+found', 'Evil', 'system/etc/overlay'):
                os.makedirs(os.path.join(data, sub))
            for f in ('Evil/evil.db', '.hidden', '..odd', 'renexus-reset.keep'):
                open(os.path.join(data, f), 'w').close()
            os.symlink('/nonexistent', os.path.join(data, 'dangling'))
            run = lambda **env: subprocess.run(['sh', sh], env=dict(os.environ, RX_AZ=data, **env), capture_output=True)
            run()                                                    # sin RX_NOMNT: no es un punto de montaje, no borra
            self.assertIn('Evil', os.listdir(data))
            run(RX_NOMNT='1')
            self.assertEqual(sorted(os.listdir(data)), ['lost+found', 'renexus-reset.keep', 'renexus-reset.mark'])
            self.assertEqual(open(os.path.join(data, 'renexus-reset.mark')).read().strip(), 'abc123')
            open(os.path.join(data, 'nuevo'), 'w').close()
            run(RX_NOMNT='1')                                        # mismo paquete: no vuelve a borrar
            self.assertIn('nuevo', os.listdir(data))

    def test_splash_asset_and_apply(self):
        import lzma, tempfile, types
        from unittest import mock
        from renexus import splash
        xz = os.path.join(ROOT, 'assets', 'splash_mx5.bgra.xz')
        self.assertEqual(len(lzma.decompress(open(xz, 'rb').read())), 480 * 800 * 4)    # framebuffer vertical BGRA
        fake = types.SimpleNamespace(extract=lambda raw, n: lzma.compress(b'\0' * (480 * 800 * 4), check=lzma.CHECK_CRC64),
                                     replace_image=lambda raw, n, data: b'NUEVO:' + data[:4], verify=lambda raw: True)
        mods = {'nexuscore': types.ModuleType('nexuscore'), 'nexuscore.vendor': types.SimpleNamespace(fitpatch=fake)}
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(sys.modules, mods):
            img = os.path.join(d, 'Update.img')
            open(img, 'wb').write(b'viejo')
            rep = {'salida': {}}
            splash.apply(img, xz, d, rep)
            self.assertTrue(open(img, 'rb').read().startswith(b'NUEVO:'))
            self.assertEqual(rep['splash']['archivo'], 'splash_mx5.bgra.xz')
            self.assertEqual(json.load(open(os.path.join(d, 'construccion.json')))['salida']['bytes'], len(open(img, 'rb').read()))
            fake.extract = lambda raw, n: lzma.compress(b'\0' * 100)                  # otro tamaño: no se toca
            open(img, 'wb').write(b'viejo')
            with self.assertRaises(ValueError):
                splash.apply(img, xz)
            self.assertEqual(open(img, 'rb').read(), b'viejo')

    def test_nexusnet_writes_default_mode(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('nn', os.path.join(MODS, 'nexusnet', 'module.py'))
        class Ctx:
            def __init__(s, params): s.params = params; s.w = {}; s.rootfs = s
            def write(s, path, data, mode=0o100644): s.w[path] = data
            def symlink(s, *a, **k): pass
            def insert_text(s, *a, **k): pass
            def append_text(s, *a, **k): pass
        src = open(os.path.join(MODS, 'nexusnet', 'module.py'), encoding='utf-8').read()
        for mode in ('rndis', 'ecm', 'ncm', 'auto'):
            c = Ctx({'net_mode': mode}); g = {'DIR': os.path.join(MODS, 'nexusnet')}
            exec(compile(src, 'module.py', 'exec'), g); g['apply'](c)
            self.assertEqual(c.w['/usr/Evil/mx5net.default'], (mode + '\n').encode())
        c = Ctx({}); g = {'DIR': os.path.join(MODS, 'nexusnet')}
        exec(compile(src, 'module.py', 'exec'), g); g['apply'](c)
        self.assertEqual(c.w['/usr/Evil/mx5net.default'], b'rndis\n')
        c = Ctx({'net_mode': 'xyz'}); g = {'DIR': os.path.join(MODS, 'nexusnet')}
        exec(compile(src, 'module.py', 'exec'), g)
        with self.assertRaises(ValueError):
            g['apply'](c)

    def test_mac_app_template_is_filled_and_zipped_with_exec_bits(self):
        import tempfile, zipfile, shutil, stat
        from renexus import macapp
        t = tempfile.mkdtemp()
        try:
            app = os.path.join(t, 'X.app')
            for rel, data in (('Contents/MacOS/Firmware Updater', b'bin'), ('Contents/Frameworks/libusb.dylib', b'lib'),
                              ('Contents/Resources/Update.img', b'old'), ('Contents/Resources/Config.json', b'{}'),
                              ('Contents/Resources/Background.png', b'png')):
                p = os.path.join(app, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(data)
            self.assertTrue(macapp.is_app(app))
            zin = os.path.join(t, 'in.zip')
            with zipfile.ZipFile(zin, 'w') as z:      # un .zip con el .app dentro se reconoce y se extrae
                for d, _, fs in os.walk(app):
                    for f in fs:
                        z.write(os.path.join(d, f), os.path.relpath(os.path.join(d, f), t))
            self.assertTrue(macapp.is_app(macapp.find_template(zin, os.path.join(t, 'w'))))
            self.assertIsNone(macapp.find_template(os.path.join(t, 'nada.img'), t))
            new, cfg = os.path.join(t, 'n.img'), os.path.join(t, 'c.json')
            open(new, 'wb').write(b'NEW'); open(cfg, 'wb').write(b'{"config":{}}')
            out = os.path.join(t, 'out'); os.makedirs(out)
            dst, zp, avisos = macapp.make_app(app, out, new, cfg, None, lambda *a: None)
            self.assertEqual(open(os.path.join(dst, macapp.RES, 'Update.img'), 'rb').read(), b'NEW')
            self.assertEqual(open(os.path.join(app, macapp.RES, 'Update.img'), 'rb').read(), b'old')   # la plantilla no se toca
            with zipfile.ZipFile(zp) as z:
                mode = z.getinfo('X.app/Contents/MacOS/Firmware Updater').external_attr >> 16
            self.assertTrue(mode & stat.S_IXUSR)
        finally:
            shutil.rmtree(t, ignore_errors=True)

    def test_block_ota_appends_hosts_once_and_is_always_selected(self):
        import renexus
        self.assertIn('block-ota', renexus.ALWAYS_MODULES)
        src = open(os.path.join(MODS, 'block-ota', 'module.py'), encoding='utf-8').read()
        class Rf:
            def __init__(s): s.d = b'127.0.0.1\tlocalhost\n127.0.1.1\tbuildroot\n'
            def read(s, p): return s.d
            def write(s, p, data, mode=0o100644, replace=None): s.d = data
        class C: pass
        c = C(); c.rootfs = Rf()
        for _ in (1, 2):                       # idempotente
            g = {}; exec(compile(src, 'module.py', 'exec'), g); g['apply'](c)
        self.assertEqual(c.rootfs.d.count(b'autoupdate.headrushfx.com'), 2)   # IPv4 + IPv6, una sola vez
        self.assertTrue(c.rootfs.d.startswith(b'127.0.0.1\tlocalhost'))

    def test_timesync_is_beta_and_left_out_by_default(self):
        meta = json.load(open(os.path.join(MODS, 'timesync', 'module.json'), encoding='utf-8'))
        self.assertTrue(meta.get('beta'))
        for m in os.listdir(MODS):
            if m not in ('timesync', 'dev'):
                self.assertFalse(json.load(open(os.path.join(MODS, m, 'module.json'), encoding='utf-8')).get('beta'), m)
        stage = R.stage_modules(False)
        try:
            self.assertNotIn('timesync', os.listdir(stage))
            self.assertNotIn('dev', os.listdir(stage))
            self.assertIn('nexusnet', os.listdir(stage))
        finally:
            import shutil
            shutil.rmtree(stage, ignore_errors=True)
        stage = R.stage_modules(True)
        try:
            self.assertIn('timesync', os.listdir(stage))
            self.assertTrue(os.path.isfile(os.path.join(stage, 'timesync', 'payload', 'nexus-time')))
        finally:
            import shutil
            shutil.rmtree(stage, ignore_errors=True)

    def test_menu_lists_timesync_as_beta_unchecked(self):
        try:
            from renexus_menu import gui
        except ImportError:
            self.skipTest('tkinter no disponible')
        self.assertIn('timesync', gui.discover_module_names())
        self.assertTrue(gui.is_beta('timesync'))
        self.assertFalse(gui.is_beta('nexusnet'))
        stage = gui.stage_modules(['nexusnet', 'dns-no-dnssec'])
        try:
            self.assertEqual(sorted(os.listdir(stage)), ['dns-no-dnssec', 'nexusnet'])
        finally:
            import shutil
            shutil.rmtree(stage, ignore_errors=True)

    def test_menu_translations_complete_and_english_default(self):
        try:
            from renexus_menu import gui
        except ImportError:
            self.skipTest('tkinter no disponible')
        self.assertEqual(gui.LANG, 'en')
        for k, (en, es) in gui.STR.items():
            self.assertTrue(en and es, k)
            self.assertEqual(sorted(re.findall(r'%[sd]', en)), sorted(re.findall(r'%[sd]', es)), k)
        self.assertEqual(gui.t('go'), 'Build package (FirmwareUpdater)')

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
        self.assertEqual(c['config']['startButtonText'], 'Install ReNexus %s' % R.VERSION)
        self.assertEqual(open(os.path.join(ROOT, 'assets', 'Background.png'), 'rb').read(8), b'\x89PNG\r\n\x1a\n')

    def test_versions_match_repo_version(self):
        gui = open(os.path.join(ROOT, 'renexus_menu', 'gui.py'), encoding='utf-8-sig').read()
        self.assertEqual(re.search(r'^VERSION = "([^"]+)"', gui, re.M).group(1), R.VERSION)
        for f in ('README.md', 'README.es.md', 'README.pt-BR.md'):
            self.assertIn('Renexus %s' % R.VERSION, open(os.path.join(ROOT, f), encoding='utf-8').read(), f)

    def test_config_gets_repo_version(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = R.write_versioned_config(os.path.join(ROOT, 'assets', 'Config.json'), d, '9.8.7')
            self.assertEqual(json.load(open(p, encoding='utf-8'))['config']['startButtonText'], 'Install ReNexus 9.8.7')


if __name__ == '__main__':
    unittest.main()
