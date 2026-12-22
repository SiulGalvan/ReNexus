"""Ventana de HR Rescue (tkinter, como el parcheador de Forge)."""
import os, queue, sys, threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import VERSION, console, core

NET_MODES = [('NCM  (Windows 11)', 'ncm'), ('RNDIS  (Windows 10)', 'rndis'), ('ECM  (macOS)', 'ecm')]


def app_dir():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.getcwd()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('HR Rescue %s - HeadRush MX5 / Gigboard / Pedalboard (no oficial)' % VERSION)
        self.minsize(760, 720)
        self.q = queue.Queue()
        self.busy = False
        pad = dict(padx=10, pady=4)

        self.model = tk.StringVar(value='pedalboard')
        f = ttk.LabelFrame(self, text='1. Modelo')
        f.pack(fill='x', **pad)
        for text, key in (('MX5', 'mx5'), ('Pedalboard', 'pedalboard'), ('Gigboard', 'gigboard')):
            ttk.Radiobutton(f, text=text, value=key, variable=self.model, command=self.update_state).pack(side='left', padx=12, pady=6)
        self.rec = ttk.Label(f, text='', foreground='#555')
        self.rec.pack(side='left', padx=12)

        self.source = tk.StringVar(value='official')
        self.own = tk.StringVar()
        f = ttk.LabelFrame(self, text='2. Firmware de partida')
        f.pack(fill='x', **pad)
        ttk.Radiobutton(f, text='Descargar el firmware 2.7 oficial de inMusic (se descarga en tu PC)', value='official',
                        variable=self.source, command=self.update_state).grid(row=0, column=0, columnspan=3, sticky='w', padx=8, pady=3)
        ttk.Radiobutton(f, text='Usar mi propio archivo (Update.img, carpeta, updater .exe/.zip; Forge u otro firmware 2.7):',
                        value='own', variable=self.source, command=self.update_state).grid(row=1, column=0, columnspan=3, sticky='w', padx=8, pady=3)
        self.own_entry = ttk.Entry(f, textvariable=self.own, width=70)
        self.own_entry.grid(row=2, column=0, sticky='we', padx=(28, 4), pady=3)
        self.own_btn = ttk.Button(f, text='Archivo...', command=self.pick_own)
        self.own_btn.grid(row=2, column=1, padx=2)
        self.own_dir = ttk.Button(f, text='Carpeta...', command=self.pick_own_dir)
        self.own_dir.grid(row=2, column=2, padx=(2, 8))
        f.columnconfigure(0, weight=1)

        f = ttk.LabelFrame(self, text='3. Qué añadir (se pueden combinar)')
        f.pack(fill='x', **pad)
        self.wipe = tk.BooleanVar(value=True)
        self.use_db = tk.BooleanVar(value=False)
        self.db = tk.StringVar()
        self.net = tk.BooleanVar(value=False)
        self.netmode = tk.StringVar(value='ncm')
        self.noevil = tk.BooleanVar(value=True)
        ttk.Checkbutton(f, text='A. Volver v3: BORRAR todos los datos de la pedalera (irreversible)',
                        variable=self.wipe, command=self.update_state).grid(row=0, column=0, columnspan=3, sticky='w', padx=8, pady=3)
        self.db_check = ttk.Checkbutton(f, text='y restaurar mi evil.db después:', variable=self.use_db, command=self.update_state)
        self.db_check.grid(row=1, column=0, sticky='w', padx=(28, 4))
        self.db_entry = ttk.Entry(f, textvariable=self.db, width=48)
        self.db_entry.grid(row=1, column=1, sticky='we', padx=4)
        self.db_btn = ttk.Button(f, text='evil.db...', command=self.pick_db)
        self.db_btn.grid(row=1, column=2, padx=(2, 8))
        self.db_msg = ttk.Label(f, text='', foreground='#555')
        self.db_msg.grid(row=2, column=0, columnspan=3, sticky='w', padx=28)
        ttk.Checkbutton(f, text='B. Red USB de diagnóstico + consola (192.168.7.1:2323). Protocolo:',
                        variable=self.net, command=self.update_state).grid(row=3, column=0, columnspan=2, sticky='w', padx=8, pady=(8, 3))
        self.net_combo = ttk.Combobox(f, state='readonly', width=20, values=[t for t, _ in NET_MODES])
        self.net_combo.current(0)
        self.net_combo.grid(row=3, column=2, padx=(2, 8), pady=(8, 3))
        self.noevil_check = ttk.Checkbutton(f, text='Modo rescate: Evil NO arranca (recomendado)',
                                            variable=self.noevil)
        self.noevil_check.grid(row=4, column=0, columnspan=3, sticky='w', padx=28)
        f.columnconfigure(1, weight=1)

        self.out = tk.StringVar(value=app_dir())
        f = ttk.LabelFrame(self, text='4. Carpeta de salida')
        f.pack(fill='x', **pad)
        ttk.Entry(f, textvariable=self.out).pack(side='left', fill='x', expand=True, padx=(8, 4), pady=6)
        ttk.Button(f, text='Cambiar...', command=self.pick_out).pack(side='left', padx=(2, 8))

        bar = ttk.Frame(self)
        bar.pack(fill='x', **pad)
        self.go = ttk.Button(bar, text='Generar y validar', command=self.start)
        self.go.pack(side='left')
        ttk.Button(bar, text='Validar un Update.img...', command=self.validate_file).pack(side='left', padx=8)
        ttk.Button(bar, text='Consola de diagnóstico...', command=self.open_console).pack(side='left')
        self.prog = ttk.Progressbar(bar, mode='determinate', length=160)
        self.prog.pack(side='right')

        self.verdict = tk.Label(self, text='', font=('Segoe UI', 12, 'bold'), anchor='w')
        self.verdict.pack(fill='x', padx=12)
        lf = ttk.Frame(self)
        lf.pack(fill='both', expand=True, **pad)
        self.log = tk.Text(lf, height=14, wrap='word', state='disabled', font=('Consolas', 9))
        sb = ttk.Scrollbar(lf, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        self.log.pack(side='left', fill='both', expand=True)
        self.log.tag_configure('ok', foreground='#0a7a2f')
        self.log.tag_configure('bad', foreground='#b00020')
        self.log.tag_configure('warn', foreground='#a35c00')
        core.LOG[0] = lambda t: self.q.put(('log', t))
        core.PROGRESS[0] = lambda g, t: self.q.put(('prog', g * 100 // max(t, 1)))
        self.update_state()
        self.after(100, self.poll)

    # ---- Zustand
    def model_info(self):
        return core.BY_KEY[self.model.get()][1]

    def update_state(self):
        m = self.model_info()
        self.rec.config(text=('Recuperación: ' + m['recovery']) if m['recovery'] else 'SIN modo recuperación con pedales')
        own = self.source.get() == 'own'
        for w in (self.own_entry, self.own_btn, self.own_dir):
            w.config(state='normal' if own else 'disabled')
        wipe = self.wipe.get()
        self.db_check.config(state='normal' if wipe else 'disabled')
        dbon = wipe and self.use_db.get()
        for w in (self.db_entry, self.db_btn):
            w.config(state='normal' if dbon else 'disabled')
        self.net_combo.config(state='readonly' if self.net.get() else 'disabled')
        self.noevil_check.config(state='normal' if self.net.get() else 'disabled')

    def pick_own(self):
        p = filedialog.askopenfilename(title='Update.img, updater .exe o .zip',
                                       filetypes=[('Firmware', '*.img *.exe *.zip *'), ('Todos', '*.*')])
        if p:
            self.own.set(p)

    def pick_own_dir(self):
        p = filedialog.askdirectory(title='Carpeta con Update.img')
        if p:
            self.own.set(p)

    def pick_db(self):
        p = filedialog.askopenfilename(title='evil.db', filetypes=[('evil.db', '*.db'), ('Todos', '*.*')])
        if p:
            self.db.set(p)
            ok, msg = core.check_db(p)
            self.db_msg.config(text=('OK: ' if ok else 'ERROR: ') + msg, foreground='#0a7a2f' if ok else '#b00020')

    def pick_out(self):
        p = filedialog.askdirectory(title='Carpeta de salida')
        if p:
            self.out.set(p)

    # ---- Log
    def write(self, text):
        tag = ('ok' if text.startswith('[OK]') else 'bad' if text.startswith('[ERROR]') or text.startswith('ERROR') else
               'warn' if text.startswith('[AVISO]') else None)
        self.log.config(state='normal')
        self.log.insert('end', text + '\n', tag)
        self.log.see('end')
        self.log.config(state='disabled')

    def poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == 'log':
                    for line in str(val).splitlines() or ['']:
                        self.write(line)
                elif kind == 'prog':
                    self.prog['value'] = val
                elif kind == 'done':
                    self.finish(*val)
        except queue.Empty:
            pass
        self.after(100, self.poll)

    # ---- Aktionen
    def start(self):
        if self.busy:
            return
        net = dict((t, k) for t, k in NET_MODES)[self.net_combo.get()] if self.net.get() else None
        wipe = self.wipe.get()
        if not wipe and not net:
            messagebox.showerror('HR Rescue', 'Elige al menos una opción (A o B).')
            return
        db = None
        if wipe and self.use_db.get():
            db = self.db.get().strip()
            if not db:
                messagebox.showerror('HR Rescue', 'Elige la evil.db a restaurar o desmarca esa opción.')
                return
            ok, msg = core.check_db(db)
            if not ok:
                messagebox.showerror('HR Rescue', 'evil.db rechazada: ' + msg)
                return
        src = None
        if self.source.get() == 'own':
            src = self.own.get().strip()
            if not src:
                messagebox.showerror('HR Rescue', 'Elige tu archivo de firmware o usa la descarga oficial.')
                return
        m = self.model_info()
        txt = 'Modelo: HeadRush %s\n\n' % m['device']
        if wipe:
            txt += ('"Volver v3" BORRARÁ TODO el contenido de la partición de datos en el primer arranque '
                    '(presets, base de datos, disco USB interno).%s Es irreversible.\n\n' %
                    (' Después se instalará tu evil.db.' if db else ' Quedará la base de datos de fábrica.'))
        if net:
            txt += 'Red de diagnóstico %s: consola de root sin contraseña por el cable USB%s.\n\n' % (
                net.upper(), '; Evil no arrancará (la pantalla queda en el logo)' if self.noevil.get() else '')
        txt += 'Aviso: %s.\n' % (m['hw'][0].upper() + m['hw'][1:])
        if not m['recovery']:
            txt += 'El %s NO tiene modo recuperación con pedales.\n' % m['device']
        txt += '\n¿Generar el firmware?'
        if not messagebox.askyesno('HR Rescue', txt, icon='warning'):
            return
        opts = core.Options(wipe=wipe, db=db, net=net, no_evil=self.noevil.get() if net else None)
        self.busy = True
        self.go.config(state='disabled')
        self.verdict.config(text='Trabajando...', fg='#555')
        self.prog['value'] = 0
        self.log.config(state='normal')
        self.log.delete('1.0', 'end')
        self.log.config(state='disabled')
        out = self.out.get().strip() or app_dir()
        mk = self.model.get()

        def work():
            try:
                res = core.build(src, mk, opts, out_parent=out, base_dir=out)
                self.q.put(('done', (res, None)))
            except core.Fail as e:
                self.q.put(('done', (None, str(e))))
            except Exception as e:                      # noqa
                import traceback
                self.q.put(('done', (None, 'Error inesperado: %s\n%s' % (e, traceback.format_exc()))))
        threading.Thread(target=work, daemon=True).start()

    def finish(self, res, err):
        self.busy = False
        self.go.config(state='normal')
        self.prog['value'] = 100 if res else 0
        if err:
            self.verdict.config(text='ERROR: no se generó el archivo', fg='#b00020')
            self.write('ERROR: ' + err)
            messagebox.showerror('HR Rescue', err)
            return
        out, rep, model = res
        for line in rep.lines:
            self.write(line)
        if out is None:                                  # solo validacion de un archivo
            self.verdict.config(text='ARCHIVO VÁLIDO' if rep.valid else 'ARCHIVO NO VÁLIDO - no lo instales',
                                fg='#0a7a2f' if rep.valid else '#b00020')
            return
        if rep.valid:
            self.verdict.config(text='ARCHIVO VÁLIDO - listo en: ' + out, fg='#0a7a2f')
            self.write('\nCarpeta: %s\nLee LEEME.txt (instrucciones) y VALIDACION.txt (informe).' % out)
            messagebox.showinfo('HR Rescue', 'Archivo generado y validado.\n\n%s\n\nLee LEEME.txt antes de instalar.' % out)
        else:
            self.verdict.config(text='ARCHIVO NO VÁLIDO - no lo instales', fg='#b00020')
            messagebox.showerror('HR Rescue', 'La validación encontró errores. No instales ese archivo.\nMira el registro.')

    def validate_file(self):
        p = filedialog.askopenfilename(title='Update.img a validar', filetypes=[('Update.img', '*.img *'), ('Todos', '*.*')])
        if not p:
            return
        self.log.config(state='normal')
        self.log.delete('1.0', 'end')
        self.log.config(state='disabled')
        self.verdict.config(text='Validando...', fg='#555')

        def work():
            try:
                rep = core.validate(open(p, 'rb').read(), deep=False)
                self.q.put(('done', ((None, rep, None), None)))
            except Exception as e:                      # noqa
                self.q.put(('done', (None, 'No se pudo validar: %s' % e)))
        self.busy = True
        threading.Thread(target=work, daemon=True).start()

    def open_console(self):
        ConsoleWindow(self)


class ConsoleWindow(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title('Consola de diagnóstico - 192.168.7.1:2323')
        self.geometry('820x560')
        top = ttk.Frame(self)
        top.pack(fill='x', padx=8, pady=6)
        ttk.Label(top, text='Antes: adaptador de red de la pedalera con IP fija 192.168.7.2 / 255.255.255.0, sin puerta de enlace.').pack(side='left')
        self.filter = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text='Quitar líneas con "serial"', variable=self.filter).pack(side='right')
        self.out = tk.Text(self, wrap='word', state='disabled', font=('Consolas', 9))
        self.out.pack(fill='both', expand=True, padx=8)
        bot = ttk.Frame(self)
        bot.pack(fill='x', padx=8, pady=6)
        self.cmd = tk.StringVar()
        e = ttk.Entry(bot, textvariable=self.cmd)
        e.pack(side='left', fill='x', expand=True)
        e.bind('<Return>', lambda _e: self.send())
        ttk.Button(bot, text='Ejecutar', command=self.send).pack(side='left', padx=4)
        ttk.Button(bot, text='Comandos sugeridos', command=self.suggested).pack(side='left')
        ttk.Button(bot, text='Guardar salida...', command=self.save).pack(side='left', padx=4)
        ttk.Button(bot, text='Reiniciar en modo actualización', command=self.to_loader).pack(side='left')
        self.q = queue.Queue()
        self.after(100, self.poll)

    def add(self, text):
        self.out.config(state='normal')
        self.out.insert('end', text + '\n')
        self.out.see('end')
        self.out.config(state='disabled')

    def run(self, cmds):
        def work():
            try:
                res = console.run(cmds)
                if self.filter.get():
                    res = console.filter_serial(res)
                self.q.put(res)
            except OSError as e:
                self.q.put('No se pudo conectar a 192.168.7.1:2323 (%s).\n¿IP fija 192.168.7.2? ¿La pedalera lleva 1 minuto encendida? ¿Es el protocolo correcto (NCM=Win11, RNDIS=Win10)?' % e)
        threading.Thread(target=work, daemon=True).start()

    def send(self):
        c = self.cmd.get().strip()
        if c:
            self.add('$ ' + c)
            self.cmd.set('')
            self.run([c])

    def suggested(self):
        self.add('$ (comandos sugeridos)')
        self.run(console.SUGGESTED)

    def to_loader(self):
        if not messagebox.askyesno('HR Rescue', 'La pedalera se reiniciará en modo actualización de firmware '
                                   '("reboot loader"). Después abre FirmwareUpdater.exe.\n\nNo probado en todos los modelos. ¿Continuar?',
                                   parent=self):
            return
        self.add('$ reboot loader')

        def work():
            try:
                console.reboot_loader()
                self.q.put('Orden enviada. Espera unos segundos y abre FirmwareUpdater.exe (la conexión se corta, es normal).')
            except OSError as e:
                self.q.put('No se pudo conectar (%s).' % e)
        threading.Thread(target=work, daemon=True).start()

    def save(self):
        p = filedialog.asksaveasfilename(defaultextension='.txt', title='Guardar salida')
        if p:
            open(p, 'w', encoding='utf-8').write(self.out.get('1.0', 'end'))

    def poll(self):
        try:
            while True:
                self.add(self.q.get_nowait())
        except queue.Empty:
            pass
        self.after(150, self.poll)


def main():
    App().mainloop()
    return 0
