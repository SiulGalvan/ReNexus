"""Pruebas del menú sin tkinter real: se carga gui.py con un tkinter falso mínimo y se miran los widgets."""
import importlib.util, os, sys, tempfile, types, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


class Var:
    default = None
    def __init__(self, master=None, value=None):
        self.v = self.default if value is None else value
    def get(self):
        return self.v
    def set(self, v):
        self.v = v


class SVar(Var):
    default = ''


class BVar(Var):
    default = False


class W:
    def __init__(self, master=None, **kw):
        self.kw, self.children, self.parent, self.shown = dict(kw), [], master, False
        if isinstance(master, W):
            master.children.append(self)
    def config(self, **kw):
        self.kw.update(kw)
    configure = config
    def __setitem__(self, k, v):
        self.kw[k] = v
    def winfo_children(self):
        return list(self.children)
    def destroy(self):
        if isinstance(self.parent, W) and self in self.parent.children:
            self.parent.children.remove(self)
    def pack(self, **kw):
        self.shown = True
    def grid(self, **kw):
        self.shown = True
    def pack_forget(self):
        self.shown = False
    grid_remove = pack_forget
    def __getattr__(self, name):          # title, minsize, after, bind, columnconfigure...
        return lambda *a, **k: None


def fake_modules():
    tk, ttk = types.ModuleType('tkinter'), types.ModuleType('tkinter.ttk')
    fd, mb = types.ModuleType('tkinter.filedialog'), types.ModuleType('tkinter.messagebox')
    sd = types.ModuleType('tkinter.simpledialog')
    mb.showerror = mb.askyesno = sd.askstring = lambda *a, **k: None
    tk.Tk = tk.Frame = tk.Label = tk.Text = tk.Canvas = W
    tk.StringVar, tk.BooleanVar = SVar, BVar
    for n in ('LabelFrame', 'Frame', 'Label', 'Checkbutton', 'Radiobutton', 'Button', 'Entry', 'Combobox', 'Progressbar', 'Scrollbar'):
        setattr(ttk, n, W)
    tk.ttk, tk.filedialog, tk.messagebox, tk.simpledialog = ttk, fd, mb, sd
    return {'tkinter': tk, 'tkinter.ttk': ttk, 'tkinter.filedialog': fd, 'tkinter.messagebox': mb, 'tkinter.simpledialog': sd}


def load_gui():
    with mock.patch.dict(sys.modules, fake_modules()):
        spec = importlib.util.spec_from_file_location('gui_under_test', os.path.join(ROOT, 'renexus_menu', 'gui.py'))
        g = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(g)
    return g


def texts(frame):
    return sorted(w.kw['text'] for w in frame.children)


class T(unittest.TestCase):
    def setUp(self):
        self.g = load_gui()
        self.g.LANG = 'en'
        self.app = self.g.App()

    def test_no_download_buttons_and_no_manual_ssh_checkbox(self):
        self.assertNotIn('download', self.g.STR)
        self.assertNotIn('use_ssh', vars(self.app))

    def test_source_bars_only_for_manual_option(self):
        a = self.app
        self.assertTrue(a.auto_download.get())           # por defecto: descarga automática
        self.assertFalse(a.src_manual.shown)
        a.auto_download.set(False)
        a.update_state()
        self.assertTrue(a.src_manual.shown)
        a.flex.set('/viejo/flex.zip')
        a.auto_download.set(True)
        a.update_state()
        self.assertFalse(a.src_manual.shown)
        self.assertEqual(a._validate_inputs()['flex'], '')   # una ruta vieja no se usa en modo automático

    def test_dev_module_asks_password_once(self):
        a, g = self.app, self.g
        def tick():
            a.module_vars['dev'].set(True)
            a.on_toggle('dev')
        for answer in (None, 'pocha', 'Pocha '):          # cancelar, minúscula, espacio de más
            with mock.patch.object(g.simpledialog, 'askstring', return_value=answer):
                tick()
            self.assertFalse(a.module_vars['dev'].get(), answer)
        with self.assertRaises(RuntimeError):             # marcado a la fuerza, sin contraseña
            a.module_vars['dev'].set(True)
            a._validate_inputs()
        a.module_vars['dev'].set(False)
        with mock.patch.object(g.simpledialog, 'askstring', return_value='Pocha') as m:
            tick()
            self.assertTrue(a.module_vars['dev'].get())
            self.assertTrue(a._validate_inputs()['selected'].count('dev'))
            a.module_vars['dev'].set(False); a.on_toggle('dev')
            tick()
            self.assertEqual(m.call_count, 1)             # ya validada en la sesión

    def test_factory_reset_is_a_ticked_option_and_warned(self):
        a, g = self.app, self.g
        self.assertNotIn('factory-reset', a.module_vars)           # no sale en la lista de módulos
        self.assertTrue(a.factory_reset.get())                     # viene marcada
        self.assertIn('factory-reset', a._selected_modules())
        with mock.patch.object(g.messagebox, 'askyesno', return_value=False) as m:
            a.start()
        self.assertIn('FACTORY RESET', m.call_args[0][1])
        a.factory_reset.set(False)
        self.assertNotIn('factory-reset', a._selected_modules())
        with mock.patch.object(g.messagebox, 'askyesno', return_value=False) as m:
            a.start()
        self.assertNotIn('FACTORY RESET', m.call_args[0][1])
        for v in a.module_vars.values():                           # la opción sola no cuenta como módulo elegido
            v.set(False)
        a.factory_reset.set(True)
        with self.assertRaises(RuntimeError):
            a._validate_inputs()

    def test_everything_lives_inside_the_scrollable_canvas(self):
        self.assertEqual(len(self.app.children), 2)                # solo lienzo + barra; el resto cuelga del lienzo

    def test_translations_complete(self):
        import re
        for k, (en, es) in self.g.STR.items():
            self.assertTrue(en and es, k)
            self.assertEqual(sorted(re.findall(r'%[sd]', en)), sorted(re.findall(r'%[sd]', es)), k)

    def test_two_module_categories(self):
        a = self.app
        self.assertEqual(a.mods_rec.kw['text'], 'Recommended modules')
        self.assertEqual(a.mods_dev.kw['text'], 'Development modules')
        self.assertEqual(texts(a.mods_dev), ['dev (beta)', 'ssh-key', 'timesync (beta)'])
        self.assertNotIn('ssh-key', texts(a.mods_rec))
        self.assertNotIn('evil-gates (beta)', texts(a.mods_rec))
        self.assertFalse(a.module_vars['dev'].get())
        self.assertTrue(a.module_vars['diag'].get())
        self.assertFalse(a.module_vars['ssh-key'].get())
        self.assertFalse(a.module_vars['timesync'].get())

    def test_options_appear_only_for_their_module(self):
        a = self.app
        a._bundled_sqlite = 'x'
        a.update_state()
        self.assertTrue(a.diag_box.shown)       # diag viene marcado
        self.assertFalse(a.ssh_box.shown)
        self.assertFalse(a.sq_manual.shown)     # sqlite integrado: sin barra de archivo
        a.module_vars['diag'].set(False)
        a.module_vars['ssh-key'].set(True)
        a.update_state()
        self.assertFalse(a.diag_box.shown)
        self.assertTrue(a.ssh_box.shown)
        a.module_vars['diag'].set(True)
        a.use_bundled_sqlite.set(False)         # "Otro"
        a.update_state()
        self.assertTrue(a.sq_manual.shown)

    def test_nexusnet_shows_network_mode_choice(self):
        a = self.app
        a._bundled_sqlite = 'x'
        a.update_state()
        self.assertTrue(a.net_box.shown)        # nexusnet viene marcado
        self.assertEqual(a.net_mode.get(), 'rndis')
        a.module_vars['nexusnet'].set(False)
        a.update_state()
        self.assertFalse(a.net_box.shown)

    def test_block_ota_is_hidden_but_always_selected(self):
        a = self.app
        self.assertNotIn('block-ota', a.module_vars)
        for v in a.module_vars.values():
            v.set(False)
        self.assertIn('block-ota', a._selected_modules())

    def test_ssh_key_requires_a_public_key(self):
        a = self.app
        a.module_vars['ssh-key'].set(True)
        with self.assertRaises(RuntimeError):
            a._validate_inputs()
        with tempfile.TemporaryDirectory() as d:
            priv, pub = os.path.join(d, 'k'), os.path.join(d, 'k.pub')
            open(priv, 'w').write('-----BEGIN OPENSSH PRIVATE KEY-----\nx')
            open(pub, 'w').write('ssh-ed25519 AAAA test')
            a.ssh_pub.set(priv)
            with self.assertRaises(RuntimeError):
                a._validate_inputs()
            a.ssh_pub.set(pub)
            self.assertEqual(a._validate_inputs()['ssh_pubkey'], 'ssh-ed25519 AAAA test')

    def test_language_switch_translates_new_texts(self):
        a = self.app
        a.lang_var.set('Español')
        a.set_language()
        self.assertEqual(a.mods_rec.kw['text'], 'Modulos recomendados')
        self.assertEqual(a.mods_dev.kw['text'], 'Modulos de desarrollo')
        self.assertEqual(a.ssh_box.kw['text'], 'ssh-key: clave publica (solo .pub)')
        self.assertFalse(a.module_vars['ssh-key'].get())    # los ticks se conservan
        a.lang_var.set('English')
        a.set_language()
        self.assertEqual(a.mods_dev.kw['text'], 'Development modules')


if __name__ == '__main__':
    unittest.main()
