"""Menu/instalador grafico para Renexus (estilo similar a HR Rescue).

Construye un paquete FirmwareUpdater/ (Update.img + Config.json + Background.png
+ exe/dll del updater MX5) usando NexusCore y los modulos de Renexus.

No incluye firmware ni binarios propietarios: el usuario aporta los updaters
oficiales (Flex Prime 5.2.0 y MX5 2.7) y el sqlite3 ARM estatico para el modulo diag.
"""
import hashlib
import os
import queue
import re
import shutil
import sys
import threading
import time
import tkinter as tk
import urllib.request
from tkinter import filedialog, messagebox, ttk

VERSION = "0.3.0-menu"

URL_FLEX = "https://cdn.inmusicbrands.com/Software/SGEE/52/HeadRush%20Flex%20Prime%205.2.0%20Firmware%20Updater%20-%20Win.exe.zip"
URL_MX5 = "https://cdn.inmusicbrands.com/HeadRush/FW/Aug24_Firmware_Updates/MX5%20v2.7/Windows%20Updater/HeadRush%20MX5%202.7%20Firmware%20Updater%20-%20Win.exe.zip"
SQLITE3_SHA1 = "de835699d712c564a69c135e7cbeefa132c5db2d"


def _base_dir():
    # Cuando se ejecuta "congelado" por PyInstaller, los datos quedan en _MEIPASS.
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    # Ejecutado desde el repo (este archivo vive en renexus_build/renexus_menu/ o renexus_menu/)
    here = os.path.dirname(os.path.abspath(__file__))
    candidate = os.path.dirname(here)
    if os.path.isdir(os.path.join(candidate, "modules")) and os.path.isdir(os.path.join(candidate, "assets")):
        return candidate
    return os.getcwd()


def _app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.getcwd()


BASE_DIR = _base_dir()
MODULES_DIR = os.path.join(BASE_DIR, "modules")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
LOCK_PATH = os.path.join(BASE_DIR, "nexuscore.lock")


def read_lock():
    d = {}
    if not os.path.exists(LOCK_PATH):
        return d
    for line in open(LOCK_PATH, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            k, v = line.split("=", 1)
            d[k.strip()] = v.strip()
        else:
            d["nexuscore"] = line.replace("nexuscore", "", 1).strip()
    return d


def _ver(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def _sha1_file(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def find_bundled_sqlite3():
    candidates = [
        os.path.join(ASSETS_DIR, "sqlite3"),
        os.path.join(ASSETS_DIR, "sqlite3-arm"),
        os.path.join(BASE_DIR, "tools", "sqlite3"),
        os.path.join(BASE_DIR, "tools", "sqlite3-arm"),
        os.path.join(_app_dir(), "sqlite3"),
        os.path.join(_app_dir(), "assets", "sqlite3"),
    ]
    for p in candidates:
        if os.path.isfile(p):
            try:
                if _sha1_file(p) == SQLITE3_SHA1:
                    return p
            except Exception:
                pass
    # fallback: any file named sqlite3 that matches hash
    for root in (ASSETS_DIR, os.path.join(BASE_DIR, "tools"), _app_dir()):
        if not os.path.isdir(root):
            continue
        for dp, _ds, fs in os.walk(root):
            for fn in fs:
                if fn.lower() in ("sqlite3", "sqlite3-arm", "sqlite3.bin"):
                    p = os.path.join(dp, fn)
                    try:
                        if _sha1_file(p) == SQLITE3_SHA1:
                            return p
                    except Exception:
                        pass
    return None


def locate_nexuscore(log):
    # 1) bundle / ya importable
    try:
        import nexuscore  # type: ignore
        return nexuscore
    except Exception:
        pass

    candidates = []
    env = os.environ.get("NEXUSCORE_PATH")
    if env:
        candidates.append(env)
    # junto al exe / cwd
    candidates.append(os.path.join(_app_dir(), "nexuscore"))
    # carpeta hermana del repo (layout del proyecto)
    candidates.append(os.path.join(os.path.dirname(BASE_DIR), "nexuscore"))
    # padre del app_dir
    candidates.append(os.path.join(os.path.dirname(_app_dir()), "nexuscore"))

    for p in candidates:
        if p and os.path.isdir(os.path.join(p, "nexuscore")) and p not in sys.path:
            sys.path.insert(0, p)
            log(f"[info] Usando NexusCore desde: {p}")
            break
    try:
        import nexuscore  # type: ignore
    except Exception as e:
        raise RuntimeError(
            "No encuentro NexusCore. Coloca la carpeta 'nexuscore' junto al exe, "
            "instala nexuscore en Python, o define NEXUSCORE_PATH.\nDetalle: %s" % e
        )

    lock = read_lock()
    spec = lock.get("nexuscore", "")
    m = re.match(r">=\s*([\d.]+)\s*,\s*<\s*([\d.]+)", spec)
    if m:
        if not (_ver(m.group(1)) <= _ver(nexuscore.VERSION) < _ver(m.group(2))):
            raise RuntimeError(
                "NexusCore %s no cumple nexuscore.lock (%s)." % (nexuscore.VERSION, spec)
            )
    expected_api = lock.get("api")
    if expected_api and str(getattr(nexuscore, "API_VERSION", "")) != str(expected_api):
        raise RuntimeError(
            "NexusCore habla la API %s y este Renexus espera la %s."
            % (getattr(nexuscore, "API_VERSION", "?"), expected_api)
        )
    return nexuscore


def load_modules(nx):
    from nexuscore import build as B  # type: ignore
    if not os.path.isdir(MODULES_DIR):
        raise RuntimeError("No encuentro la carpeta de modulos: %s" % MODULES_DIR)
    mods = B.load_modules([MODULES_DIR])
    return B, mods


def discover_module_names():
    names = []
    if not os.path.isdir(MODULES_DIR):
        return names
    for name in sorted(os.listdir(MODULES_DIR)):
        p = os.path.join(MODULES_DIR, name)
        if os.path.isdir(p) and os.path.exists(os.path.join(p, "module.json")):
            names.append(name)
    return names


def download_file(url, dest, progress_cb, log):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": "RenexusMenu/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        got = 0
        last = 0.0
        while True:
            chunk = r.read(1024 * 256)
            if not chunk:
                break
            f.write(chunk)
            got += len(chunk)
            now = time.time()
            if now - last > 0.4:
                last = now
                progress_cb(got, total)
    os.replace(tmp, dest)
    log("[OK] Descargado: %s (%d MB)" % (os.path.basename(dest), os.path.getsize(dest) // (1024 * 1024)))
    return dest


def prepare_firmware_source(path, work_dir, log):
    """Devuelve una ruta que nexuscore.sfx.unpack entienda (.img/.exe/carpeta).
    Si es .zip, lo extrae y busca Update.img o un updater .exe dentro."""
    p = os.path.abspath(path)
    low = p.lower()
    if os.path.isdir(p):
        return p
    if low.endswith(".img") or os.path.basename(low).startswith("update.img"):
        return p
    if low.endswith(".zip"):
        extract_dir = os.path.join(work_dir, "extract_" + os.path.splitext(os.path.basename(p))[0])
        if os.path.exists(extract_dir):
            shutil.rmtree(extract_dir, ignore_errors=True)
        os.makedirs(extract_dir, exist_ok=True)
        log("[info] Extrayendo ZIP: %s" % os.path.basename(p))
        import zipfile
        with zipfile.ZipFile(p, "r") as z:
            z.extractall(extract_dir)
        # prefer Update.img
        for root, _ds, fs in os.walk(extract_dir):
            for fn in fs:
                if fn.lower() == "update.img":
                    found = os.path.join(root, fn)
                    log("[info] Update.img encontrado: %s" % found)
                    return found
        # then exe
        exes = []
        for root, _ds, fs in os.walk(extract_dir):
            for fn in fs:
                if fn.lower().endswith(".exe"):
                    exes.append(os.path.join(root, fn))
        if exes:
            exes.sort(key=lambda x: os.path.getsize(x), reverse=True)
            log("[info] Updater encontrado: %s" % os.path.basename(exes[0]))
            return exes[0]
        raise RuntimeError("No se encontro Update.img ni updater .exe dentro del ZIP: %s" % p)
    # .exe or other: let nexuscore handle it
    return p

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Renexus %s - Menu de instalacion (MX5) [no oficial]" % VERSION)
        self.minsize(860, 760)
        self.q = queue.Queue()
        self.busy = False
        self.module_vars = {}
        self._downloaded_files = set()

        pad = dict(padx=10, pady=4)

        top = ttk.Frame(self)
        top.pack(fill="x", **pad)
        ttk.Label(top, text="Renexus - Generador de Update.img (MX5)", font=("Segoe UI", 13, "bold")).pack(anchor="w")
        warn = ("No oficial, bajo tu propio riesgo. No incluye firmware ni binarios. "
                "Puedes seleccionar los updaters manualmente o dejar que el programa los descargue desde los enlaces oficiales.")
        ttk.Label(top, text=warn, foreground="#a35c00", wraplength=820, justify="left").pack(anchor="w", pady=(2, 0))

        # 1. Inputs
        f = ttk.LabelFrame(self, text="1. Archivos de origen")
        f.pack(fill="x", **pad)
        self.flex = tk.StringVar()
        self.mx5 = tk.StringVar()
        self.sqlite3 = tk.StringVar()
        self.auto_download = tk.BooleanVar(value=True)
        self.use_bundled_sqlite = tk.BooleanVar(value=True)

        ttk.Checkbutton(f, text="Descargar automaticamente firmwares oficiales si faltan (Flex 5.2.0 + MX5 2.7 Win)",
                        variable=self.auto_download, command=self.update_state).grid(row=0, column=0, columnspan=4, sticky="w", padx=8, pady=(6, 2))

        self._row_file(f, 1, "Flex Prime 5.2.0 (.exe/.zip/.img):", self.flex, self.pick_flex,
                       [("Firmware/Zip", "*.exe *.img *.zip *"), ("Todos", "*.*")], dl_cmd=self.download_flex)
        self._row_file(f, 2, "MX5 2.7 (.exe/.zip/.img):", self.mx5, self.pick_mx5,
                       [("Firmware/Zip", "*.exe *.img *.zip *"), ("Todos", "*.*")], dl_cmd=self.download_mx5)
        ttk.Label(f, text="(Del MX5 se toma tambien FirmwareUpdater.exe/libusb-1.0.dll si el origen es updater .exe/.zip)", 
                  foreground="#555").grid(row=3, column=0, columnspan=4, sticky="w", padx=28, pady=(0, 4))

        bundled = find_bundled_sqlite3()
        self._bundled_sqlite = bundled
        self.sqlite_check = ttk.Checkbutton(f, text="Usar sqlite3 ARM integrado (recomendado)", variable=self.use_bundled_sqlite, command=self.update_state)
        self.sqlite_check.grid(row=4, column=0, columnspan=4, sticky="w", padx=8, pady=(4, 2))
        self.sqlite_status = ttk.Label(f, text=("Detectado: %s" % bundled) if bundled else "No se detecto sqlite3 integrado (puedes seleccionarlo manualmente).", 
                                       foreground=("#0a7a2f" if bundled else "#a35c00"))
        self.sqlite_status.grid(row=5, column=0, columnspan=4, sticky="w", padx=28, pady=(0, 2))
        self._row_file(f, 6, "sqlite3 ARM estatico (manual):", self.sqlite3, self.pick_sqlite3,
                       [("sqlite3/bin", "*sqlite3* *.bin *"), ("Todos", "*.*")])
        f.columnconfigure(1, weight=1)

        # 2. Modules
        f2 = ttk.LabelFrame(self, text="2. Modulos a incluir (reproducen 0.8.1 por defecto)")
        f2.pack(fill="x", **pad)
        mods_frame = ttk.Frame(f2)
        mods_frame.pack(fill="x", padx=8, pady=6)
        self.mods_status = ttk.Label(f2, text="Cargando modulos...", foreground="#555")
        self.mods_status.pack(anchor="w", padx=8, pady=(0, 6))
        self.mods_frame = mods_frame

        # 3. SSH key optional
        f3 = ttk.LabelFrame(self, text="3. Opcional: clave SSH publica (solo .pub)")
        f3.pack(fill="x", **pad)
        self.use_ssh = tk.BooleanVar(value=False)
        self.ssh_pub = tk.StringVar()
        ttk.Checkbutton(f3, text="Agregar mi clave publica a authorized_keys (modulo ssh-key)", 
                        variable=self.use_ssh, command=self.update_state).grid(row=0, column=0, columnspan=3, sticky="w", padx=8, pady=3)
        self.ssh_entry = ttk.Entry(f3, textvariable=self.ssh_pub, width=70)
        self.ssh_entry.grid(row=1, column=0, columnspan=2, sticky="we", padx=(28, 4), pady=3)
        self.ssh_btn = ttk.Button(f3, text="Elegir .pub...", command=self.pick_ssh)
        self.ssh_btn.grid(row=1, column=2, padx=(2, 8), pady=3)
        self.ssh_msg = ttk.Label(f3, text="Nunca uses la clave privada (id_rsa). Solo la publica (.pub).", foreground="#555")
        self.ssh_msg.grid(row=2, column=0, columnspan=3, sticky="w", padx=28, pady=(0, 4))
        f3.columnconfigure(1, weight=1)

        # 4. Output
        f4 = ttk.LabelFrame(self, text="4. Carpeta de salida")
        f4.pack(fill="x", **pad)
        self.out = tk.StringVar(value=_app_dir())
        ttk.Entry(f4, textvariable=self.out).pack(side="left", fill="x", expand=True, padx=(8, 4), pady=6)
        ttk.Button(f4, text="Cambiar...", command=self.pick_out).pack(side="left", padx=(2, 8))

        # Actions
        bar = ttk.Frame(self)
        bar.pack(fill="x", **pad)
        self.go = ttk.Button(bar, text="Generar paquete (FirmwareUpdater)", command=self.start)
        self.go.pack(side="left")
        self.check_btn = ttk.Button(bar, text="Verificar modulos (check)", command=self.check_modules)
        self.check_btn.pack(side="left", padx=8)
        ttk.Button(bar, text="Abrir carpeta salida", command=self.open_out).pack(side="left")
        self.prog = ttk.Progressbar(bar, mode="determinate", length=220)
        self.prog.pack(side="right")
        self.prog_label = ttk.Label(bar, text="")
        self.prog_label.pack(side="right", padx=6)

        # Verdict / log
        self.verdict = tk.Label(self, text="", font=("Segoe UI", 11, "bold"), anchor="w")
        self.verdict.pack(fill="x", padx=12)
        lf = ttk.Frame(self)
        lf.pack(fill="both", expand=True, **pad)
        self.log = tk.Text(lf, height=14, wrap="word", state="disabled", font=("Consolas", 9))
        sb = ttk.Scrollbar(lf, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)
        self.log.tag_configure("ok", foreground="#0a7a2f")
        self.log.tag_configure("bad", foreground="#b00020")
        self.log.tag_configure("warn", foreground="#a35c00")
        self.log.tag_configure("info", foreground="#555555")

        self.after(100, self.poll)
        self.populate_modules()
        self.update_state()

    def _row_file(self, parent, row, label, var, cmd, filetypes, dl_cmd=None):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=8, pady=4)
        ent = ttk.Entry(parent, textvariable=var, width=72)
        ent.grid(row=row, column=1, sticky="we", padx=4, pady=4)
        ttk.Button(parent, text="Elegir...", command=cmd).grid(row=row, column=2, padx=(2, 4), pady=4)
        if dl_cmd is not None:
            ttk.Button(parent, text="Descargar", command=dl_cmd).grid(row=row, column=3, padx=(2, 8), pady=4)
        return ent

    def populate_modules(self):
        for w in self.mods_frame.winfo_children():
            w.destroy()
        self.module_vars.clear()
        names = discover_module_names()
        if not names:
            self.mods_status.config(text="No se encontraron modulos en: %s" % MODULES_DIR, foreground="#b00020")
            return
        for i, name in enumerate(names):
            var = tk.BooleanVar(value=True)
            self.module_vars[name] = var
            cb = ttk.Checkbutton(self.mods_frame, text=name, variable=var)
            cb.grid(row=i // 2, column=i % 2, sticky="w", padx=10, pady=2)
        self.mods_status.config(text="%d modulo(s) detectados. Desmarca los que no quieras incluir." % len(names), foreground="#555")

    def update_state(self):
        ssh_on = self.use_ssh.get()
        state = "normal" if ssh_on else "disabled"
        self.ssh_entry.config(state=state)
        self.ssh_btn.config(state=state)
        # sqlite manual enabled only when not using bundled or no bundled found
        use_bundled = self.use_bundled_sqlite.get() and bool(self._bundled_sqlite)
        if self._bundled_sqlite:
            self.sqlite_check.config(state="normal")
        else:
            self.use_bundled_sqlite.set(False)
            self.sqlite_check.config(state="disabled")
        # manual entry always available as fallback
        # (no hard disable, but we show status)

    def pick_flex(self):
        p = filedialog.askopenfilename(title="Flex Prime 5.2.0", filetypes=[("Firmware", "*.exe *.img *.zip *"), ("Todos", "*.*")])
        if p: self.flex.set(p)

    def pick_mx5(self):
        p = filedialog.askopenfilename(title="MX5 2.7", filetypes=[("Firmware", "*.exe *.img *.zip *"), ("Todos", "*.*")])
        if p: self.mx5.set(p)

    def pick_sqlite3(self):
        p = filedialog.askopenfilename(title="sqlite3 ARM estatico", filetypes=[("sqlite3/bin", "*sqlite3* *.bin *"), ("Todos", "*.*")])
        if p:
            self.sqlite3.set(p)
            self._validate_sqlite_path(p)

    def pick_ssh(self):
        p = filedialog.askopenfilename(title="Clave publica SSH (.pub)", filetypes=[("Clave publica", "*.pub"), ("Todos", "*.*")])
        if p:
            self.ssh_pub.set(p)
            self.validate_ssh_file(p)

    def pick_out(self):
        p = filedialog.askdirectory(title="Carpeta de salida")
        if p: self.out.set(p)

    def open_out(self):
        p = self.out.get().strip() or _app_dir()
        try:
            if os.name == "nt":
                os.startfile(p)  # type: ignore[attr-defined]
            else:
                import subprocess
                subprocess.Popen(["xdg-open", p])
        except Exception as e:
            messagebox.showerror("Renexus", "No se pudo abrir la carpeta: %s" % e)

    def validate_ssh_file(self, path):
        try:
            txt = open(path, encoding="utf-8", errors="ignore").read().strip()
        except Exception as e:
            self.ssh_msg.config(text="No se pudo leer: %s" % e, foreground="#b00020")
            return False
        if "PRIVATE KEY" in txt:
            self.ssh_msg.config(text="ERROR: Ese archivo es una clave PRIVADA. Usa la .pub.", foreground="#b00020")
            return False
        if not txt.startswith(("ssh-", "ecdsa-", "sk-ssh-", "sk-ecdsa-")):
            self.ssh_msg.config(text="Aviso: no parece una clave publica SSH tipica. Verifica el archivo.", foreground="#a35c00")
            return True
        self.ssh_msg.config(text="OK: clave publica detectada.", foreground="#0a7a2f")
        return True

    def _validate_sqlite_path(self, path):
        try:
            h = _sha1_file(path)
        except Exception as e:
            self.sqlite_status.config(text="No se pudo leer sqlite3: %s" % e, foreground="#b00020")
            return False
        if h == SQLITE3_SHA1:
            self.sqlite_status.config(text="OK: sqlite3 ARM valido (sha1 coincide).", foreground="#0a7a2f")
            return True
        self.sqlite_status.config(text="AVISO: sha1 no coincide con el esperado por diag (%s)." % h[:12], foreground="#a35c00")
        return False

    # Log / queue
    def log_write(self, text, tag=None):
        self.log.config(state="normal")
        if tag is None:
            if text.startswith("[OK]") or text.startswith("Listo"):
                tag = "ok"
            elif text.startswith("ERROR") or text.startswith("[ERROR]"):
                tag = "bad"
            elif text.startswith("AVISO") or text.startswith("[AVISO]") or text.startswith("[warn]"):
                tag = "warn"
            elif text.startswith("[info]") or text.startswith("[dl]"):
                tag = "info"
        self.log.insert("end", text + "\n", tag)
        self.log.see("end")
        self.log.config(state="disabled")

    def poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "log":
                    for line in str(val).splitlines() or [""]:
                        self.log_write(line)
                elif kind == "prog":
                    got, total = val
                    if total:
                        self.prog.config(mode="determinate", maximum=total)
                        self.prog["value"] = got
                        self.prog_label.config(text="%d%% (%d/%d MB)" % (got * 100 // total, got // (1024*1024), total // (1024*1024)))
                    else:
                        self.prog.config(mode="indeterminate")
                        self.prog.start(10)
                        self.prog_label.config(text="%d MB" % (got // (1024*1024)))
                elif kind == "prog_done":
                    self.prog.stop()
                    self.prog.config(mode="determinate")
                    self.prog["value"] = 0
                    self.prog_label.config(text="")
                elif kind == "done":
                    self._finish(*val)
        except queue.Empty:
            pass
        self.after(100, self.poll)

    def set_busy(self, busy, msg=""):
        self.busy = busy
        state = "disabled" if busy else "normal"
        for w in (self.go, self.check_btn):
            w.config(state=state)
        if busy:
            self.prog.config(mode="indeterminate")
            self.prog.start(10)
            self.verdict.config(text=msg or "Trabajando...", fg="#555")
        else:
            self.prog.stop()
            self.prog.config(mode="determinate")
            self.prog["value"] = 0
            self.prog_label.config(text="")

    def _finish(self, ok, msg):
        self.set_busy(False)
        self.q.put(("prog_done", None))
        if ok:
            self.verdict.config(text=msg, fg="#0a7a2f")
        else:
            self.verdict.config(text=msg, fg="#b00020")

    def _download_dir(self):
        d = os.path.join(_app_dir(), "descargas_renexus")
        os.makedirs(d, exist_ok=True)
        return d

    def download_flex(self):
        if self.busy:
            return
        dest = os.path.join(self._download_dir(), "HeadRush_Flex_Prime_5.2.0_Win.zip")
        self._start_download("Flex Prime 5.2.0", URL_FLEX, dest, self.flex)

    def download_mx5(self):
        if self.busy:
            return
        dest = os.path.join(self._download_dir(), "HeadRush_MX5_2.7_Win.zip")
        self._start_download("MX5 2.7 (Win)", URL_MX5, dest, self.mx5)

    def _start_download(self, label, url, dest, var):
        if os.path.exists(dest) and os.path.getsize(dest) > 1024 * 1024:
            if messagebox.askyesno("Renexus", "%s ya existe:\n%s\n\nUsar el archivo existente?" % (label, dest)):
                var.set(dest)
                self._downloaded_files.add(os.path.abspath(dest))
                self.log_write("[info] Usando descarga existente: %s" % dest)
                return
        self.log_write("[info] Descargando %s..." % label)
        self.log_write("[info] URL: %s" % url)
        self.set_busy(True, "Descargando %s..." % label)

        def work():
            try:
                def log(msg): self.q.put(("log", msg))
                def prog(got, total): self.q.put(("prog", (got, total)))
                download_file(url, dest, prog, log)
                self._downloaded_files.add(os.path.abspath(dest))
                var.set(dest)
                self.q.put(("prog_done", None))
                self.q.put(("done", (True, "Descarga completa: %s" % label)))
            except Exception as e:
                self.q.put(("log", "ERROR descargando %s: %s" % (label, e)))
                self.q.put(("done", (False, "Fallo la descarga de %s" % label)))
        threading.Thread(target=work, daemon=True).start()

    def _ensure_firmware_file(self, label, current_path, url, default_name, log, prog):
        p = (current_path or "").strip()
        if p and os.path.exists(p):
            log("[info] %s: usando archivo local: %s" % (label, p))
            return p
        if not self.auto_download.get():
            raise RuntimeError("Falta el archivo de %s. Seleccionalo o activa la descarga automatica." % label)
        dest = os.path.join(self._download_dir(), default_name)
        if os.path.exists(dest) and os.path.getsize(dest) > 1024 * 1024:
            log("[info] %s: usando descarga existente: %s" % (label, dest))
            self._downloaded_files.add(os.path.abspath(dest))
            return dest
        log("[info] %s: descargando desde URL oficial..." % label)
        log("[info] URL: %s" % url)
        download_file(url, dest, prog, log)
        self._downloaded_files.add(os.path.abspath(dest))
        return dest

    def _ensure_sqlite3(self, log):
        if self.use_bundled_sqlite.get() and self._bundled_sqlite and os.path.exists(self._bundled_sqlite):
            h = _sha1_file(self._bundled_sqlite)
            if h != SQLITE3_SHA1:
                raise RuntimeError("El sqlite3 integrado no coincide con el sha1 esperado.")
            log("[info] sqlite3: usando binario integrado (%s)" % self._bundled_sqlite)
            return self._bundled_sqlite
        p = self.sqlite3.get().strip()
        if p and os.path.exists(p):
            h = _sha1_file(p)
            if h != SQLITE3_SHA1:
                log("[AVISO] sqlite3 seleccionado no coincide con sha1 esperado por diag (%s)." % h)
                log("[AVISO] Se intentara usar igual, pero el modulo diag puede rechazarlo.")
            else:
                log("[info] sqlite3: OK (sha1 verificado)")
            return p
        # try auto-discover in common places
        found = find_bundled_sqlite3()
        if found:
            self._bundled_sqlite = found
            log("[info] sqlite3: encontrado automaticamente: %s" % found)
            return found
        raise RuntimeError("No se encontro sqlite3 ARM. Selecciona el binario manualmente o coloca 'assets/sqlite3' junto al programa.")

    def _selected_modules(self):
        selected = [name for name, var in self.module_vars.items() if var.get()]
        return selected

    def _validate_inputs(self, for_build=True):
        flex = self.flex.get().strip()
        mx5 = self.mx5.get().strip()
        sqlite3 = self.sqlite3.get().strip()
        out = self.out.get().strip() or _app_dir()
        selected = self._selected_modules()
        if not selected:
            raise RuntimeError("Selecciona al menos un modulo.")

        ssh_pubkey = None
        if self.use_ssh.get() or ("ssh-key" in selected and self.ssh_pub.get().strip()):
            p = self.ssh_pub.get().strip()
            if self.use_ssh.get() and (not p or not os.path.exists(p)):
                raise RuntimeError("Marcaste SSH pero no elegiste una clave publica (.pub).")
            if p:
                if not os.path.exists(p):
                    raise RuntimeError("La clave publica SSH seleccionada no existe.")
                txt = open(p, encoding="utf-8", errors="ignore").read().strip()
                if "PRIVATE KEY" in txt:
                    raise RuntimeError("El archivo SSH seleccionado es una CLAVE PRIVADA. Usa la .pub.")
                if not txt:
                    raise RuntimeError("El archivo .pub esta vacio.")
                ssh_pubkey = txt

        # for_build: allow missing flex/mx5 when auto_download is on (resolved later)
        if for_build:
            if (not flex or not os.path.exists(flex)) and not self.auto_download.get():
                raise RuntimeError("Selecciona el archivo de Flex Prime 5.2.0 (.exe/.zip/.img) o activa descarga automatica.")
            if (not mx5 or not os.path.exists(mx5)) and not self.auto_download.get():
                raise RuntimeError("Selecciona el archivo de MX5 2.7 (.exe/.zip/.img) o activa descarga automatica.")
            if "diag" in selected:
                has_bundled = self.use_bundled_sqlite.get() and self._bundled_sqlite and os.path.exists(self._bundled_sqlite)
                has_manual = sqlite3 and os.path.exists(sqlite3)
                if not has_bundled and not has_manual and not find_bundled_sqlite3():
                    raise RuntimeError("El modulo diag requiere sqlite3 ARM. Seleccionalo o coloca assets/sqlite3.")

        return {
            "flex": flex,
            "mx5": mx5,
            "sqlite3": sqlite3,
            "out": out,
            "selected": selected,
            "ssh_pubkey": ssh_pubkey,
        }

    def check_modules(self):
        if self.busy:
            return
        self.log.config(state="normal"); self.log.delete("1.0", "end"); self.log.config(state="disabled")
        self.set_busy(True, "Verificando modulos...")

        def work():
            try:
                def log(msg): self.q.put(("log", msg))
                nx = locate_nexuscore(log)
                B, mods = load_modules(nx)
                selected = set(self._selected_modules())
                if selected:
                    mods = [m for m in mods if m[1] in selected]
                B.check_declared(mods)
                names = ", ".join(m[1] for m in mods)
                log("[OK] Sin choques entre %d modulo(s): %s" % (len(mods), names))
                log("[info] NexusCore %s (API %s)" % (getattr(nx, "VERSION", "?"), getattr(nx, "API_VERSION", "?")))
                self.q.put(("done", (True, "Verificacion OK: sin choques")))
            except Exception as e:
                self.q.put(("log", "ERROR: %s" % e))
                self.q.put(("done", (False, "Fallo la verificacion")))
        threading.Thread(target=work, daemon=True).start()

    def start(self):
        if self.busy:
            return
        try:
            cfg = self._validate_inputs(for_build=True)
        except Exception as e:
            messagebox.showerror("Renexus", str(e))
            return

        selected = cfg["selected"]
        warn_lines = []
        if "ssh-key" in selected and not cfg["ssh_pubkey"]:
            warn_lines.append("- ssh-key seleccionado sin clave .pub: no se pasara ssh_pubkey (puede fallar segun el modulo).")
        if "evil-gates" in selected:
            warn_lines.append("- evil-gates aplica parches verificados por sha256 (como en 0.8.1).")
        if self.auto_download.get() and ((not cfg["flex"] or not os.path.exists(cfg["flex"])) or (not cfg["mx5"] or not os.path.exists(cfg["mx5"]))):
            warn_lines.append("- Se descargaran firmwares oficiales faltantes desde inMusic (requiere internet).")

        msg = "Se va a generar el paquete Renexus con estos modulos:\n\n  " + ", ".join(selected)
        msg += "\n\nSalida: " + os.path.join(cfg["out"], "FirmwareUpdater")
        if warn_lines:
            msg += "\n\nAvisos:\n" + "\n".join(warn_lines)
        msg += "\n\nEsto puede tardar varios minutos y usar ~1 GB de RAM. Continuar?"
        if not messagebox.askyesno("Renexus", msg):
            return

        self.log.config(state="normal"); self.log.delete("1.0", "end"); self.log.config(state="disabled")
        self.set_busy(True, "Preparando...")

        def work():
            try:
                def log(msg): self.q.put(("log", msg))
                def prog(got, total): self.q.put(("prog", (got, total)))

                flex_src = self._ensure_firmware_file("Flex Prime 5.2.0", cfg["flex"], URL_FLEX, "HeadRush_Flex_Prime_5.2.0_Win.zip", log, prog)
                mx5_src = self._ensure_firmware_file("MX5 2.7 (Win)", cfg["mx5"], URL_MX5, "HeadRush_MX5_2.7_Win.zip", log, prog)
                self.q.put(("prog_done", None))

                prep_dir = os.path.join(cfg["out"], "_trabajo", "descargas")
                flex = prepare_firmware_source(flex_src, os.path.join(prep_dir, "flex"), log)
                mx5 = prepare_firmware_source(mx5_src, os.path.join(prep_dir, "mx5"), log)

                log("[info] Cargando NexusCore...")
                nx = locate_nexuscore(log)
                B, mods = load_modules(nx)
                sel = set(cfg["selected"])
                mods = [m for m in mods if m[1] in sel]
                missing = sel - {m[1] for m in mods}
                if missing:
                    raise RuntimeError("Modulos no encontrados: %s" % ", ".join(sorted(missing)))
                log("[info] Modulos: %s" % ", ".join(m[1] for m in mods))
                log("[info] Verificando choques...")
                B.check_declared(mods)

                params = {}
                if "diag" in sel:
                    params["sqlite3"] = self._ensure_sqlite3(log)
                else:
                    # harmless to include if user selected it
                    try:
                        params["sqlite3"] = self._ensure_sqlite3(log)
                    except Exception:
                        pass
                if cfg["ssh_pubkey"]:
                    params["ssh_pubkey"] = cfg["ssh_pubkey"]
                elif "ssh-key" in sel:
                    log("[AVISO] ssh-key seleccionado sin clave publica: no se pasara ssh_pubkey.")

                pkg = {
                    "folder": "FirmwareUpdater",
                    "config": os.path.join(ASSETS_DIR, "Config.json"),
                    "background": os.path.join(ASSETS_DIR, "Background.png"),
                }
                for k in ("config", "background"):
                    if not os.path.exists(pkg[k]):
                        raise RuntimeError("Falta asset requerido: %s" % pkg[k])

                log("[info] Iniciando build (esto puede tardar varios minutos)...")
                log("[info] Flex: %s" % flex)
                log("[info] MX5 : %s" % mx5)
                log("[info] Out : %s" % cfg["out"])

                dst, rep = B.build(flex, mx5, cfg["out"], [MODULES_DIR], params, package=pkg)

                # Limpieza de descargas temporales (solo si el build termino OK)
                # Solo elimina archivos descargados por esta app (carpeta descargas_renexus).
                cleanup_paths = []
                dl_dir = self._download_dir()
                for pth in list(self._downloaded_files):
                    if not pth:
                        continue
                    ap = os.path.abspath(pth)
                    try:
                        if os.path.commonpath([ap, os.path.abspath(dl_dir)]) == os.path.abspath(dl_dir):
                            if ap not in cleanup_paths:
                                cleanup_paths.append(ap)
                    except Exception:
                        pass
                for pth in cleanup_paths:
                    try:
                        if os.path.exists(pth):
                            os.remove(pth)
                            log("[info] Descarga eliminada: %s" % os.path.basename(pth))
                        part = pth + ".part"
                        if os.path.exists(part):
                            os.remove(part)
                    except Exception as ce:
                        log("[AVISO] No se pudo eliminar descarga %s: %s" % (pth, ce))
                # limpiar carpetas de extraccion temporales
                try:
                    prep_root = os.path.join(cfg["out"], "_trabajo", "descargas")
                    if os.path.isdir(prep_root):
                        shutil.rmtree(prep_root, ignore_errors=True)
                        log("[info] Temporales de extraccion eliminados.")
                except Exception:
                    pass
                # si la carpeta de descargas quedo vacia, eliminarla
                try:
                    dl_dir = self._download_dir()
                    if os.path.isdir(dl_dir) and not os.listdir(dl_dir):
                        os.rmdir(dl_dir)
                except Exception:
                    pass

                log("")
                log("[OK] Listo: %s" % dst)
                sha = ((rep or {}).get("salida") or {}).get("Update.img_sha256")
                if sha:
                    log("[OK] Update.img sha256: %s" % sha)
                for w in (rep or {}).get("avisos", []) or []:
                    log("[AVISO] %s" % w)
                log("")
                log("Siguiente paso: abre FirmwareUpdater.exe en la carpeta de salida con la MX5 en modo actualizacion.")
                log("Si aportaste el MX5 como Update.img suelto, pueden faltar FirmwareUpdater.exe/libusb-1.0.dll.")
                self.q.put(("done", (True, "Paquete generado: %s" % dst)))
            except Exception as e:
                self.q.put(("log", "ERROR: %s" % e))
                self.q.put(("done", (False, "Fallo la generacion")))
        threading.Thread(target=work, daemon=True).start()


def main():
    try:
        from ctypes import windll  # type: ignore
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    try:
        app = App()
    except Exception as e:
        # Si falla la GUI (p.ej. tkinter roto), al menos dejar rastro visible en consola.
        msg = "ERROR iniciando Renexus Menu: %s" % e
        try:
            import traceback
            traceback.print_exc()
        except Exception:
            pass
        print(msg)
        return 1

    app.log_write("[info] Base: %s" % BASE_DIR)
    app.log_write("[info] Modulos: %s" % MODULES_DIR)
    lock = read_lock()
    if lock:
        app.log_write("[info] nexuscore.lock: nexuscore=%s api=%s" % (lock.get("nexuscore", "?"), lock.get("api", "?")))
    if app._bundled_sqlite:
        app.log_write("[info] sqlite3 integrado detectado: %s" % app._bundled_sqlite)
    else:
        app.log_write("[AVISO] No se detecto sqlite3 integrado. Puedes seleccionarlo manualmente.")
    app.log_write("[info] Selecciona archivos o usa descarga automatica y pulsa 'Generar paquete'.")
    app.mainloop()
    return 0
