"""Menu/instalador grafico para Renexus (estilo similar a HR Rescue).

Construye un paquete FirmwareUpdater/ (Update.img + Config.json + Background.png
+ exe/dll del updater MX5) usando NexusCore y los modulos de Renexus.

No incluye firmware ni binarios propietarios: el usuario aporta los updaters
oficiales (Flex Prime 5.2.0 y MX5 2.7) y el sqlite3 ARM estatico para el modulo diag.
"""
import hashlib
import json
import os
import queue
import re
import shutil
import sys
import tempfile
import threading
import time
import tkinter as tk
import urllib.request
from tkinter import filedialog, messagebox, simpledialog, ttk

VERSION = "1.0.2"

# Modulos de la categoria "desarrollo": vienen desmarcados y se muestran aparte de los recomendados.
DEV_MODULES = ("dev", "ssh-key", "timesync")
# Modulos que el menu no lista: se controlan con una opcion propia.
OPTION_MODULES = ("factory-reset", "block-ota")   # ocultos de la lista; block-ota siempre va (renexus.ALWAYS_MODULES)
# Compuerta de interfaz (no es seguridad real): el modulo "dev" solo se incluye si se escribe esta contrasena.
DEV_PW_SHA256 = "398e3f812f9f11b69c5b1d957981048ee7d94b41f6ef76efbff79f42f14a938f"

URL_FLEX = "https://cdn.inmusicbrands.com/Software/SGEE/52/HeadRush%20Flex%20Prime%205.2.0%20Firmware%20Updater%20-%20Win.exe.zip"
URL_MX5 = "https://cdn.inmusicbrands.com/HeadRush/FW/Aug24_Firmware_Updates/MX5%20v2.7/Windows%20Updater/HeadRush%20MX5%202.7%20Firmware%20Updater%20-%20Win.exe.zip"
SQLITE3_SHA1 = "de835699d712c564a69c135e7cbeefa132c5db2d"

# Idioma de la interfaz: ingles por defecto; se cambia con el selector de la esquina superior derecha.
LANG = "en"

STR = {
    'title': ('Renexus %s - Install menu (MX5) [unofficial]', 'Renexus %s - Menu de instalacion (MX5) [no oficial]'),
    'head': ('Renexus - Update.img builder (MX5)', 'Renexus - Generador de Update.img (MX5)'),
    'warn': ('Unofficial, use at your own risk. It includes no firmware or binaries. You can pick the updaters yourself or let the program download them from the official links.', 'No oficial, bajo tu propio riesgo. No incluye firmware ni binarios. Puedes seleccionar los updaters manualmente o dejar que el programa los descargue desde los enlaces oficiales.'),
    'lang_label': ('Language:', 'Idioma:'),
    'sec1': ('1. Source files', '1. Archivos de origen'),
    'auto_dl': ('Download the official firmwares automatically (Flex 5.2.0 + MX5 2.7 Win)', 'Descargar automaticamente los firmwares oficiales (Flex 5.2.0 + MX5 2.7 Win)'),
    'manual_src': ('Select the firmware files manually', 'Seleccionar los archivos de firmware manualmente'),
    'row_flex': ('Flex Prime 5.2.0 (.exe/.zip/.app/.img):', 'Flex Prime 5.2.0 (.exe/.zip/.app/.img):'),
    'row_mx5': ('MX5 2.7 (.exe/.zip/.app/.img):', 'MX5 2.7 (.exe/.zip/.app/.img):'),
    'mx5_note': ('(FirmwareUpdater.exe/libusb-1.0.dll are also taken from the MX5 source if it is an updater .exe/.zip)', '(Del MX5 se toma tambien FirmwareUpdater.exe/libusb-1.0.dll si el origen es updater .exe/.zip)'),
    'sqlite_use': ('Use bundled ARM sqlite3 (recommended)', 'Usar sqlite3 ARM integrado (recomendado)'),
    'sqlite_found': ('Detected: %s', 'Detectado: %s'),
    'sqlite_none': ('No bundled sqlite3 detected (you can select it manually).', 'No se detecto sqlite3 integrado (puedes seleccionarlo manualmente).'),
    'row_sqlite': ('sqlite3 file:', 'Archivo sqlite3:'),
    'choose': ('Choose...', 'Elegir...'),
    'ft_fw': ('Firmware/Zip', 'Firmware/Zip'),
    'ft_all': ('All', 'Todos'),
    'sec2': ('2. Modules to include', '2. Modulos a incluir'),
    'mods_loading': ('Loading modules...', 'Cargando modulos...'),
    'mods_none': ('No modules found in: %s', 'No se encontraron modulos en: %s'),
    'mods_found': ('%d module(s) detected. Recommended modules start ticked; development modules start unticked.', '%d modulo(s) detectados. Los recomendados vienen marcados; los de desarrollo, desmarcados.'),
    'cat_rec': ('Recommended modules', 'Modulos recomendados'),
    'cat_dev': ('Development modules', 'Modulos de desarrollo'),
    'dev_pw_ask': ('Enter the password to enable the "dev" module:', 'Escribe la contrasena para activar el modulo "dev":'),
    'dev_pw_bad': ('Wrong password. The "dev" module stays off.', 'Contrasena incorrecta. El modulo "dev" queda desactivado.'),
    'v_dev': ('The "dev" module needs its password: untick it and tick it again.', 'El modulo "dev" requiere su contrasena: desmarcalo y vuelve a marcarlo.'),
    'sec_opts': ('Installation options', 'Opciones de instalacion'),
    'opt_reset': ('Factory reset on the first boot after installing (recommended)', 'Reset de fabrica en el primer arranque tras instalar (recomendado)'),
    'opt_reset_note': ('Erases ALL data on the pedal (presets, database, USB disk, settings). Back it up first.', 'Borra TODOS los datos de la pedalera (presets, base de datos, disco USB, ajustes). Haz un respaldo antes.'),
    'splash_done': ('Boot splash replaced with the Renexus image.', 'Pantalla de arranque reemplazada por la imagen de Renexus.'),
    'sec_net': ('nexusnet: USB network mode (choose it by your computer)', 'nexusnet: modo de red USB (segun tu sistema operativo)'),
    'net_rndis': ('RNDIS - Windows 10', 'RNDIS - Windows 10'),
    'net_ecm': ('ECM - macOS / Android', 'ECM - macOS / Android'),
    'net_ncm': ('NCM - Windows 11', 'NCM - Windows 11'),
    'net_auto': ('Auto (tries each mode until traffic flows)', 'Auto (prueba cada modo hasta detectar trafico)'),
    'sec_diag': ('diag: static ARM sqlite3', 'diag: sqlite3 ARM estatico'),
    'sec_ssh': ('ssh-key: public key (.pub only)', 'ssh-key: clave publica (solo .pub)'),
    'sqlite_other': ('Other (choose a file)', 'Otro (elegir archivo)'),
    'sec3': ('3. Output folder', '3. Carpeta de salida'),
    'ssh_pick': ('Choose .pub...', 'Elegir .pub...'),
    'ssh_note': ('Never use the private key (id_rsa). Only the public one (.pub).', 'Nunca uses la clave privada (id_rsa). Solo la publica (.pub).'),
    'change': ('Change...', 'Cambiar...'),
    'go': ('Build package (FirmwareUpdater)', 'Generar paquete (FirmwareUpdater)'),
    'check': ('Check modules', 'Verificar modulos (check)'),
    'open_out': ('Open output folder', 'Abrir carpeta salida'),
    'd_flex': ('Flex Prime 5.2.0', 'Flex Prime 5.2.0'),
    'd_mx5': ('MX5 2.7', 'MX5 2.7'),
    'd_sqlite': ('Static ARM sqlite3', 'sqlite3 ARM estatico'),
    'd_ssh': ('SSH public key (.pub)', 'Clave publica SSH (.pub)'),
    'ft_pub': ('Public key', 'Clave publica'),
    'd_out': ('Output folder', 'Carpeta de salida'),
    'open_fail': ('Could not open the folder: %s', 'No se pudo abrir la carpeta: %s'),
    'ssh_read_fail': ('Could not read: %s', 'No se pudo leer: %s'),
    'ssh_private': ('ERROR: That file is a PRIVATE key. Use the .pub file.', 'ERROR: Ese archivo es una clave PRIVADA. Usa la .pub.'),
    'ssh_odd': ('Warning: this does not look like a typical SSH public key. Check the file.', 'Aviso: no parece una clave publica SSH tipica. Verifica el archivo.'),
    'ssh_ok': ('OK: public key detected.', 'OK: clave publica detectada.'),
    'sq_read_fail': ('Could not read sqlite3: %s', 'No se pudo leer sqlite3: %s'),
    'sq_ok': ('OK: valid ARM sqlite3 (sha1 matches).', 'OK: sqlite3 ARM valido (sha1 coincide).'),
    'sq_bad': ('WARNING: sha1 does not match the one diag expects (%s).', 'AVISO: sha1 no coincide con el esperado por diag (%s).'),
    'working': ('Working...', 'Trabajando...'),
    'downloaded': ('[OK] Downloaded: %s (%d MB)', '[OK] Descargado: %s (%d MB)'),
    'ensure_local': ('[info] %s: using local file: %s', '[info] %s: usando archivo local: %s'),
    'ensure_missing': ('The %s file is missing. Select it or enable automatic download.', 'Falta el archivo de %s. Seleccionalo o activa la descarga automatica.'),
    'ensure_existing': ('[info] %s: using existing download: %s', '[info] %s: usando descarga existente: %s'),
    'ensure_dl': ('[info] %s: downloading from the official URL...', '[info] %s: descargando desde URL oficial...'),
    'sq_emb_bad': ('The bundled sqlite3 does not match the expected sha1.', 'El sqlite3 integrado no coincide con el sha1 esperado.'),
    'sq_emb_use': ('[info] sqlite3: using bundled binary (%s)', '[info] sqlite3: usando binario integrado (%s)'),
    'sq_sel_bad1': ('[WARN] The selected sqlite3 does not match the sha1 diag expects (%s).', '[AVISO] sqlite3 seleccionado no coincide con sha1 esperado por diag (%s).'),
    'sq_sel_bad2': ('[WARN] It will be used anyway, but the diag module may reject it.', '[AVISO] Se intentara usar igual, pero el modulo diag puede rechazarlo.'),
    'sq_sel_ok': ('[info] sqlite3: OK (sha1 verified)', '[info] sqlite3: OK (sha1 verificado)'),
    'sq_auto': ('[info] sqlite3: found automatically: %s', '[info] sqlite3: encontrado automaticamente: %s'),
    'sq_missing': ("ARM sqlite3 not found. Select the binary manually or put 'assets/sqlite3' next to the program.", "No se encontro sqlite3 ARM. Selecciona el binario manualmente o coloca 'assets/sqlite3' junto al programa."),
    'v_nomod': ('Select at least one module.', 'Selecciona al menos un modulo.'),
    'v_ssh_none': ('The ssh-key module needs an existing public key file (.pub).', 'El modulo ssh-key requiere un archivo de clave publica (.pub) existente.'),
    'v_ssh_private': ('The selected SSH file is a PRIVATE KEY. Use the .pub file.', 'El archivo SSH seleccionado es una CLAVE PRIVADA. Usa la .pub.'),
    'v_ssh_empty': ('The .pub file is empty.', 'El archivo .pub esta vacio.'),
    'v_flex': ('Select the Flex Prime 5.2.0 file (.exe/.zip/.img) or enable automatic download.', 'Selecciona el archivo de Flex Prime 5.2.0 (.exe/.zip/.img) o activa descarga automatica.'),
    'v_mx5': ('Select the MX5 2.7 file (.exe/.zip/.img) or enable automatic download.', 'Selecciona el archivo de MX5 2.7 (.exe/.zip/.img) o activa descarga automatica.'),
    'v_diag': ('The diag module needs the ARM sqlite3. Select it or put assets/sqlite3.', 'El modulo diag requiere sqlite3 ARM. Seleccionalo o coloca assets/sqlite3.'),
    'checking': ('Checking modules...', 'Verificando modulos...'),
    'chk_log': ('[OK] No conflicts among %d module(s): %s', '[OK] Sin choques entre %d modulo(s): %s'),
    'chk_ok': ('Check OK: no conflicts', 'Verificacion OK: sin choques'),
    'chk_fail': ('Check failed', 'Fallo la verificacion'),
    'w_evil': ('- evil-gates applies sha256-verified patches (as in 0.8.1).', '- evil-gates aplica parches verificados por sha256 (como en 0.8.1).'),
    'w_reset': ('- FACTORY RESET (module factory-reset): the first time the pedal boots after installing, ALL its data is erased (presets, database, USB disk contents and settings). Back it up first (RespaldoEvil). This cannot be undone. Untick the Factory reset option if you do not want it.', '- RESET DE FABRICA (modulo factory-reset): la primera vez que arranque la pedalera tras instalar, se BORRAN TODOS sus datos (presets, base de datos, contenido del disco USB y ajustes). Haz un respaldo antes (RespaldoEvil). No se puede deshacer. Desmarca la opcion Reset de fabrica si no lo quieres.'),
    'w_beta': ('- BETA modules included: %s. They may change or fail in future versions.', '- Modulos BETA incluidos: %s. Pueden cambiar o fallar en versiones futuras.'),
    'w_dl': ('- Missing official firmwares will be downloaded from inMusic (requires internet).', '- Se descargaran firmwares oficiales faltantes desde inMusic (requiere internet).'),
    'c_head': ('The Renexus package will be built with these modules:\n\n  ', 'Se va a generar el paquete Renexus con estos modulos:\n\n  '),
    'c_out': ('\n\nOutput: ', '\n\nSalida: '),
    'c_warn': ('\n\nNotices:\n', '\n\nAvisos:\n'),
    'c_tail': ('\n\nThis can take several minutes and use ~1 GB of RAM. Continue?', '\n\nEsto puede tardar varios minutos y usar ~1 GB de RAM. Continuar?'),
    'preparing': ('Preparing...', 'Preparando...'),
    'nx_loading': ('[info] Loading NexusCore...', '[info] Cargando NexusCore...'),
    'mods_missing': ('Modules not found: %s', 'Modulos no encontrados: %s'),
    'log_mods': ('[info] Modules: %s', '[info] Modulos: %s'),
    'log_check': ('[info] Checking for conflicts...', '[info] Verificando choques...'),
    'asset_missing': ('Required asset missing: %s', 'Falta asset requerido: %s'),
    'build_start': ('[info] Starting build (this can take several minutes)...', '[info] Iniciando build (esto puede tardar varios minutos)...'),
    'dl_removed': ('[info] Download removed: %s', '[info] Descarga eliminada: %s'),
    'dl_rm_fail': ('[WARN] Could not remove download %s: %s', '[AVISO] No se pudo eliminar descarga %s: %s'),
    'tmp_removed': ('[info] Extraction temporaries removed.', '[info] Temporales de extraccion eliminados.'),
    'done_line': ('[OK] Done: %s', '[OK] Listo: %s'),
    'warn_item': ('[WARN] %s', '[AVISO] %s'),
    'next1': ('Next step: open FirmwareUpdater.exe in the output folder with the MX5 in update mode.', 'Siguiente paso: abre FirmwareUpdater.exe en la carpeta de salida con la MX5 en modo actualizacion.'),
    'next_mac': ('Next step (macOS): copy the .app to the Mac and, if it was not built there, run the two commands in LEEME_MAC.txt. Then open it with the MX5 in update mode.', 'Siguiente paso (macOS): copia la .app al Mac y, si no se genero alli, ejecuta los dos comandos de LEEME_MAC.txt. Luego abrela con la MX5 en modo actualizacion.'),
    'mac_need_app': ('On macOS pick the MX5 2.7 updater for Mac (.app or .zip) as the MX5 source; automatic download only provides the Windows one.', 'En macOS elige como origen de la MX5 el updater 2.7 para Mac (.app o .zip); la descarga automatica solo trae el de Windows.'),
    'next2': ('If you supplied the MX5 as a standalone Update.img, FirmwareUpdater.exe/libusb-1.0.dll may be missing.', 'Si aportaste el MX5 como Update.img suelto, pueden faltar FirmwareUpdater.exe/libusb-1.0.dll.'),
    'gen_ok': ('Package generated: %s', 'Paquete generado: %s'),
    'gen_fail': ('Build failed', 'Fallo la generacion'),
    'nx_from': ('[info] Using NexusCore from: %s', '[info] Usando NexusCore desde: %s'),
    'nx_missing': ("NexusCore not found. Put the 'nexuscore' folder next to the exe, install nexuscore in Python, or set NEXUSCORE_PATH.\nDetail: %s", "No encuentro NexusCore. Coloca la carpeta 'nexuscore' junto al exe, instala nexuscore en Python, o define NEXUSCORE_PATH.\nDetalle: %s"),
    'nx_lock': ('NexusCore %s does not satisfy nexuscore.lock (%s).', 'NexusCore %s no cumple nexuscore.lock (%s).'),
    'nx_api': ('NexusCore speaks API %s and this Renexus expects %s.', 'NexusCore habla la API %s y este Renexus espera la %s.'),
    'no_mods_dir': ('Modules folder not found: %s', 'No encuentro la carpeta de modulos: %s'),
    'extracting': ('[info] Extracting ZIP: %s', '[info] Extrayendo ZIP: %s'),
    'found_img': ('[info] Update.img found: %s', '[info] Update.img encontrado: %s'),
    'found_exe': ('[info] Updater found: %s', '[info] Updater encontrado: %s'),
    'zip_empty': ('No Update.img or updater .exe found inside the ZIP: %s', 'No se encontro Update.img ni updater .exe dentro del ZIP: %s'),
    'm_base': ('[info] Base: %s', '[info] Base: %s'),
    'm_mods': ('[info] Modules: %s', '[info] Modulos: %s'),
    'm_lock': ('[info] nexuscore.lock: nexuscore=%s api=%s', '[info] nexuscore.lock: nexuscore=%s api=%s'),
    'm_sq': ('[info] Bundled sqlite3 detected: %s', '[info] sqlite3 integrado detectado: %s'),
    'm_nosq': ('[WARN] No bundled sqlite3 detected. You can select it manually.', '[AVISO] No se detecto sqlite3 integrado. Puedes seleccionarlo manualmente.'),
    'm_hint': ("[info] Pick files or use automatic download and press 'Build package'.", "[info] Selecciona archivos o usa descarga automatica y pulsa 'Generar paquete'."),
}


def t(key, *args):
    text = STR[key][0 if LANG == "en" else 1]
    return text % args if args else text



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
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
from renexus import splash, macapp, ALWAYS_MODULES  # noqa: E402  (pantalla de arranque de Renexus; actualizador de macOS)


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
            log(t("nx_from", p))
            break
    try:
        import nexuscore  # type: ignore
    except Exception as e:
        raise RuntimeError(t("nx_missing", e))

    lock = read_lock()
    spec = lock.get("nexuscore", "")
    m = re.match(r">=\s*([\d.]+)\s*,\s*<\s*([\d.]+)", spec)
    if m:
        if not (_ver(m.group(1)) <= _ver(nexuscore.VERSION) < _ver(m.group(2))):
            raise RuntimeError(t("nx_lock", nexuscore.VERSION, spec))
    expected_api = lock.get("api")
    if expected_api and str(getattr(nexuscore, "API_VERSION", "")) != str(expected_api):
        raise RuntimeError(t("nx_api", getattr(nexuscore, "API_VERSION", "?"), expected_api))
    return nexuscore


def load_modules(nx):
    from nexuscore import build as B  # type: ignore
    if not os.path.isdir(MODULES_DIR):
        raise RuntimeError(t("no_mods_dir", MODULES_DIR))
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


def module_meta(name):
    """module.json de un modulo (dict vacio si no se puede leer)."""
    try:
        with open(os.path.join(MODULES_DIR, name, "module.json"), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def is_beta(name):
    return bool(module_meta(name).get("beta"))


def write_versioned_config(src, dst_dir, version):
    """Copia Config.json a dst_dir con el texto del botón 'Install ReNexus <version>' (misma versión que el repositorio)."""
    c = json.load(open(src, encoding='utf-8'))
    c['config']['startButtonText'] = 'Install ReNexus %s' % version
    dst = os.path.join(dst_dir, 'Config.json')
    with open(dst, 'w', encoding='utf-8') as f:
        json.dump(c, f, indent=4, ensure_ascii=False)
        f.write('\n')
    return dst


def stage_modules(selected):
    """Copia solo los modulos elegidos a una carpeta temporal y la devuelve.
    NexusCore carga todos los modulos de las carpetas que recibe, asi que esta es la forma de
    construir unicamente con la seleccion (y de dejar fuera los beta que no se marcaron)."""
    stage = tempfile.mkdtemp(prefix="renexus_mods_")
    for name in selected:
        shutil.copytree(os.path.join(MODULES_DIR, name), os.path.join(stage, name),
                        ignore=shutil.ignore_patterns("__pycache__"))
    return stage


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
    log(t("downloaded", os.path.basename(dest), os.path.getsize(dest) // (1024 * 1024)))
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
        log(t("extracting", os.path.basename(p)))
        import zipfile
        with zipfile.ZipFile(p, "r") as z:
            z.extractall(extract_dir)
        # prefer Update.img
        for root, _ds, fs in os.walk(extract_dir):
            for fn in fs:
                if fn.lower() == "update.img":
                    found = os.path.join(root, fn)
                    log(t("found_img", found))
                    return found
        # then exe
        exes = []
        for root, _ds, fs in os.walk(extract_dir):
            for fn in fs:
                if fn.lower().endswith(".exe"):
                    exes.append(os.path.join(root, fn))
        if exes:
            exes.sort(key=lambda x: os.path.getsize(x), reverse=True)
            log(t("found_exe", os.path.basename(exes[0])))
            return exes[0]
        raise RuntimeError(t("zip_empty", p))
    # .exe or other: let nexuscore handle it
    return p

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(t("title", VERSION))
        self.geometry("900x760")
        self.minsize(700, 400)
        self.q = queue.Queue()
        self.busy = False
        self.module_vars = {}
        self._downloaded_files = set()
        self._dev_ok = False   # contrasena de "dev" ya validada en esta sesion
        self._tr = []          # (widget, clave, opcion): se vuelve a traducir al cambiar de idioma

        pad = dict(padx=10, pady=4)

        # Toda la interfaz va dentro de un lienzo con barra de desplazamiento vertical (ventanas bajas o pantallas chicas).
        # shortcut: la rueda del raton solo se atiende en Windows (<MouseWheel>), que es la plataforma del menu.
        canvas = tk.Canvas(self, highlightthickness=0)
        vsb = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        body = ttk.Frame(canvas)
        win = canvas.create_window((0, 0), window=body, anchor="nw")
        body.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win, width=e.width))
        self.bind_all("<MouseWheel>", lambda e: None if isinstance(e.widget, tk.Text)
                      else canvas.yview_scroll(int(-e.delta / 120), "units"))

        top = ttk.Frame(body)
        top.pack(fill="x", **pad)
        hdr = ttk.Frame(top)
        hdr.pack(fill="x")
        # Selector de idioma, esquina superior derecha
        self.lang_var = tk.StringVar(value="English")
        self.lang_box = ttk.Combobox(hdr, textvariable=self.lang_var, values=["English", "Espa\u00f1ol"], state="readonly", width=10)
        self.lang_box.pack(side="right")
        self.lang_box.bind("<<ComboboxSelected>>", self.set_language)
        self._r(ttk.Label(hdr), "lang_label").pack(side="right", padx=(0, 6))
        self._r(ttk.Label(hdr, font=("Segoe UI", 13, "bold")), "head").pack(side="left")
        self._r(ttk.Label(top, foreground="#a35c00", wraplength=820, justify="left"), "warn").pack(anchor="w", pady=(2, 0))

        # 1. Inputs
        f = self._r(ttk.LabelFrame(body), "sec1")
        f.pack(fill="x", **pad)
        self.flex = tk.StringVar()
        self.mx5 = tk.StringVar()
        self.sqlite3 = tk.StringVar()
        self.auto_download = tk.BooleanVar(value=True)
        self.use_bundled_sqlite = tk.BooleanVar(value=True)
        self.net_mode = tk.StringVar(value="rndis")

        self._r(ttk.Radiobutton(f, variable=self.auto_download, value=True, command=self.update_state), "auto_dl").grid(
            row=0, column=0, sticky="w", padx=8, pady=(6, 2))
        self._r(ttk.Radiobutton(f, variable=self.auto_download, value=False, command=self.update_state), "manual_src").grid(
            row=1, column=0, sticky="w", padx=8, pady=2)
        self.src_manual = ttk.Frame(f)
        self.src_manual.grid(row=2, column=0, sticky="we", padx=(20, 0))
        self._row_file(self.src_manual, 0, "row_flex", self.flex, self.pick_flex)
        self._row_file(self.src_manual, 1, "row_mx5", self.mx5, self.pick_mx5)
        self._r(ttk.Label(self.src_manual, foreground="#555"), "mx5_note").grid(row=2, column=0, columnspan=3, sticky="w", padx=8, pady=(0, 4))
        self.src_manual.columnconfigure(1, weight=1)
        self._bundled_sqlite = find_bundled_sqlite3()
        f.columnconfigure(0, weight=1)

        # 2. Modules
        f2 = self._r(ttk.LabelFrame(body), "sec2")
        f2.pack(fill="x", **pad)
        self.mods_rec = self._r(ttk.LabelFrame(f2), "cat_rec")
        self.mods_rec.pack(fill="x", padx=8, pady=(6, 2))
        self.mods_dev = self._r(ttk.LabelFrame(f2), "cat_dev")
        self.mods_dev.pack(fill="x", padx=8, pady=(2, 4))
        self.mods_status = ttk.Label(f2, text=t("mods_loading"), foreground="#555")
        self.mods_status.pack(anchor="w", padx=8, pady=(0, 6))

        # Opciones que solo aparecen si se marca el modulo que las necesita (ver update_state)
        self.opt_host = ttk.Frame(body)
        self.opt_host.pack(fill="x", padx=10)
        self._opt_shown = ()

        self.net_box = self._r(ttk.LabelFrame(self.opt_host), "sec_net")
        for i, (mode, key) in enumerate((("rndis", "net_rndis"), ("ecm", "net_ecm"), ("ncm", "net_ncm"), ("auto", "net_auto"))):
            self._r(ttk.Radiobutton(self.net_box, variable=self.net_mode, value=mode), key).grid(
                row=i, column=0, sticky="w", padx=8, pady=(4 if i == 0 else 1, 4 if i == 3 else 1))

        self.diag_box = self._r(ttk.LabelFrame(self.opt_host), "sec_diag")
        self.sqlite_rb = self._r(ttk.Radiobutton(self.diag_box, variable=self.use_bundled_sqlite, value=True,
                                                 command=self.update_state), "sqlite_use")
        self.sqlite_rb.grid(row=0, column=0, sticky="w", padx=8, pady=(4, 2))
        self._r(ttk.Radiobutton(self.diag_box, variable=self.use_bundled_sqlite, value=False,
                                command=self.update_state), "sqlite_other").grid(row=1, column=0, sticky="w", padx=8, pady=2)
        self.sq_manual = ttk.Frame(self.diag_box)
        self.sq_manual.grid(row=2, column=0, sticky="we", padx=(20, 0))
        self._row_file(self.sq_manual, 0, "row_sqlite", self.sqlite3, self.pick_sqlite3)
        self.sq_manual.columnconfigure(1, weight=1)
        self.sqlite_status = ttk.Label(self.diag_box)
        self.sqlite_status.grid(row=3, column=0, sticky="w", padx=28, pady=(0, 4))
        self.diag_box.columnconfigure(0, weight=1)

        self.ssh_box = self._r(ttk.LabelFrame(self.opt_host), "sec_ssh")
        self.ssh_pub = tk.StringVar()
        self.ssh_entry = ttk.Entry(self.ssh_box, textvariable=self.ssh_pub, width=70)
        self.ssh_entry.grid(row=0, column=0, sticky="we", padx=(8, 4), pady=3)
        self._r(ttk.Button(self.ssh_box, command=self.pick_ssh), "ssh_pick").grid(row=0, column=1, padx=(2, 8), pady=3)
        self.ssh_msg = ttk.Label(self.ssh_box)
        self.ssh_msg.grid(row=1, column=0, columnspan=2, sticky="w", padx=8, pady=(0, 4))
        self.refresh_ssh_msg()
        self.ssh_box.columnconfigure(0, weight=1)

        # Opciones de instalacion
        f_opt = self._r(ttk.LabelFrame(body), "sec_opts")
        f_opt.pack(fill="x", **pad)
        self.factory_reset = tk.BooleanVar(value=True)
        self._r(ttk.Checkbutton(f_opt, variable=self.factory_reset), "opt_reset").pack(anchor="w", padx=8, pady=(4, 0))
        self._r(ttk.Label(f_opt, foreground="#a35c00", wraplength=780, justify="left"), "opt_reset_note").pack(
            anchor="w", padx=28, pady=(0, 4))

        # 3. Output
        f4 = self._r(ttk.LabelFrame(body), "sec3")
        f4.pack(fill="x", **pad)
        self.out = tk.StringVar(value=_app_dir())
        ttk.Entry(f4, textvariable=self.out).pack(side="left", fill="x", expand=True, padx=(8, 4), pady=6)
        self._r(ttk.Button(f4, command=self.pick_out), "change").pack(side="left", padx=(2, 8))

        # Actions
        bar = ttk.Frame(body)
        bar.pack(fill="x", **pad)
        self.go = self._r(ttk.Button(bar, command=self.start), "go")
        self.go.pack(side="left")
        self.check_btn = self._r(ttk.Button(bar, command=self.check_modules), "check")
        self.check_btn.pack(side="left", padx=8)
        self._r(ttk.Button(bar, command=self.open_out), "open_out").pack(side="left")
        self.prog = ttk.Progressbar(bar, mode="determinate", length=220)
        self.prog.pack(side="right")
        self.prog_label = ttk.Label(bar, text="")
        self.prog_label.pack(side="right", padx=6)

        # Verdict / log
        self.verdict = tk.Label(body, text="", font=("Segoe UI", 11, "bold"), anchor="w")
        self.verdict.pack(fill="x", padx=12)
        lf = ttk.Frame(body)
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

    def _r(self, widget, key, opt="text"):
        """Registra el widget para traducirlo y le pone el texto del idioma actual."""
        self._tr.append((widget, key, opt))
        widget.config(**{opt: t(key)})
        return widget

    def set_language(self, _evt=None):
        global LANG
        LANG = "es" if self.lang_var.get().startswith("Esp") else "en"
        self.title(t("title", VERSION))
        for w, key, opt in self._tr:
            w.config(**{opt: t(key)})
        self.populate_modules()
        self.refresh_sqlite_status()
        self.refresh_ssh_msg()

    def refresh_sqlite_status(self):
        p = self.sqlite3.get().strip()
        if not self.use_bundled_sqlite.get():
            if p and os.path.exists(p):
                self._validate_sqlite_path(p)
            else:
                self.sqlite_status.config(text="")
        elif self._bundled_sqlite:
            self.sqlite_status.config(text=t("sqlite_found", self._bundled_sqlite), foreground="#0a7a2f")
        else:
            self.sqlite_status.config(text=t("sqlite_none"), foreground="#a35c00")

    def refresh_ssh_msg(self):
        p = self.ssh_pub.get().strip()
        if p and os.path.exists(p):
            self.validate_ssh_file(p)
        else:
            self.ssh_msg.config(text=t("ssh_note"), foreground="#555")

    def _row_file(self, parent, row, label_key, var, cmd):
        self._r(ttk.Label(parent), label_key).grid(row=row, column=0, sticky="w", padx=8, pady=4)
        ent = ttk.Entry(parent, textvariable=var, width=72)
        ent.grid(row=row, column=1, sticky="we", padx=4, pady=4)
        self._r(ttk.Button(parent, command=cmd), "choose").grid(row=row, column=2, padx=(2, 8), pady=4)
        return ent

    def populate_modules(self):
        cats = (self.mods_rec, self.mods_dev)
        for fr in cats:
            for w in fr.winfo_children():
                w.destroy()
        keep = {n: v.get() for n, v in self.module_vars.items()}
        self.module_vars.clear()
        names = [n for n in discover_module_names() if n not in OPTION_MODULES]
        if not names:
            self.mods_status.config(text=t("mods_none", MODULES_DIR), foreground="#b00020")
            return
        count = {fr: 0 for fr in cats}
        for name in names:
            beta = is_beta(name)
            dev = name in DEV_MODULES
            fr = self.mods_dev if dev else self.mods_rec
            var = tk.BooleanVar(value=keep.get(name, not (dev or beta)))
            self.module_vars[name] = var
            i = count[fr]
            count[fr] += 1
            ttk.Checkbutton(fr, text=(name + " (beta)") if beta else name, variable=var,
                            command=lambda n=name: self.on_toggle(n)).grid(row=i // 2, column=i % 2, sticky="w", padx=10, pady=2)
        self.mods_status.config(text=t("mods_found", len(names)), foreground="#555")

    def on_toggle(self, name):
        """Marcar \"dev\" pide la contrasena (una vez por sesion); si falla, se desmarca."""
        var = self.module_vars[name]
        if name == "dev" and var.get() and not self._dev_ok:
            pw = simpledialog.askstring("Renexus", t("dev_pw_ask"), show="*", parent=self)
            if pw is not None and hashlib.sha256(pw.encode("utf-8")).hexdigest() == DEV_PW_SHA256:
                self._dev_ok = True
            else:
                var.set(False)
                if pw is not None:
                    messagebox.showerror("Renexus", t("dev_pw_bad"))
        self.update_state()

    def update_state(self):
        """Muestra solo lo necesario: barras de archivos si el origen es manual, modo de red si va nexusnet, sqlite3 si va diag, clave .pub si va ssh-key."""
        if self.auto_download.get():
            self.src_manual.grid_remove()
        else:
            self.src_manual.grid()
        sel = self._selected_modules()
        boxes = (("nexusnet", self.net_box), ("diag", self.diag_box), ("ssh-key", self.ssh_box))
        want = tuple(m for m, _ in boxes if m in sel)
        if want != self._opt_shown:
            for _, box in boxes:
                box.pack_forget()
            for m, box in boxes:
                if m in want:
                    box.pack(fill="x", pady=4)
            self._opt_shown = want
        if self._bundled_sqlite:
            self.sqlite_rb.config(state="normal")
        else:
            self.use_bundled_sqlite.set(False)
            self.sqlite_rb.config(state="disabled")
        if self.use_bundled_sqlite.get():
            self.sq_manual.grid_remove()
        else:
            self.sq_manual.grid()
        self.refresh_sqlite_status()

    def pick_flex(self):
        p = filedialog.askopenfilename(title=t("d_flex"), filetypes=[(t("ft_fw"), "*.exe *.img *.zip *.app *"), (t("ft_all"), "*.*")])
        if p: self.flex.set(p)

    def pick_mx5(self):
        p = filedialog.askopenfilename(title=t("d_mx5"), filetypes=[(t("ft_fw"), "*.exe *.img *.zip *.app *"), (t("ft_all"), "*.*")])
        if p: self.mx5.set(p)

    def pick_sqlite3(self):
        p = filedialog.askopenfilename(title=t("d_sqlite"), filetypes=[("sqlite3/bin", "*sqlite3* *.bin *"), (t("ft_all"), "*.*")])
        if p:
            self.sqlite3.set(p)
            self._validate_sqlite_path(p)

    def pick_ssh(self):
        p = filedialog.askopenfilename(title=t("d_ssh"), filetypes=[(t("ft_pub"), "*.pub"), (t("ft_all"), "*.*")])
        if p:
            self.ssh_pub.set(p)
            self.validate_ssh_file(p)

    def pick_out(self):
        p = filedialog.askdirectory(title=t("d_out"))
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
            messagebox.showerror("Renexus", t("open_fail", e))

    def validate_ssh_file(self, path):
        try:
            txt = open(path, encoding="utf-8", errors="ignore").read().strip()
        except Exception as e:
            self.ssh_msg.config(text=t("ssh_read_fail", e), foreground="#b00020")
            return False
        if "PRIVATE KEY" in txt:
            self.ssh_msg.config(text=t("ssh_private"), foreground="#b00020")
            return False
        if not txt.startswith(("ssh-", "ecdsa-", "sk-ssh-", "sk-ecdsa-")):
            self.ssh_msg.config(text=t("ssh_odd"), foreground="#a35c00")
            return True
        self.ssh_msg.config(text=t("ssh_ok"), foreground="#0a7a2f")
        return True

    def _validate_sqlite_path(self, path):
        try:
            h = _sha1_file(path)
        except Exception as e:
            self.sqlite_status.config(text=t("sq_read_fail", e), foreground="#b00020")
            return False
        if h == SQLITE3_SHA1:
            self.sqlite_status.config(text=t("sq_ok"), foreground="#0a7a2f")
            return True
        self.sqlite_status.config(text=t("sq_bad", h[:12]), foreground="#a35c00")
        return False

    # Log / queue
    def log_write(self, text, tag=None):
        self.log.config(state="normal")
        if tag is None:
            if text.startswith("[OK]") or text.startswith(("Listo", "Done")):
                tag = "ok"
            elif text.startswith("ERROR") or text.startswith("[ERROR]"):
                tag = "bad"
            elif text.startswith(("AVISO", "[AVISO]", "WARNING", "[WARN]", "[warn]")):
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
            self.verdict.config(text=msg or t("working"), fg="#555")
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

    def _ensure_firmware_file(self, label, current_path, url, default_name, log, prog):
        p = (current_path or "").strip()
        if p and os.path.exists(p):
            log(t("ensure_local", label, p))
            return p
        if not self.auto_download.get():
            raise RuntimeError(t("ensure_missing", label))
        dest = os.path.join(self._download_dir(), default_name)
        if os.path.exists(dest) and os.path.getsize(dest) > 1024 * 1024:
            log(t("ensure_existing", label, dest))
            self._downloaded_files.add(os.path.abspath(dest))
            return dest
        log(t("ensure_dl", label))
        log("[info] URL: %s" % url)
        download_file(url, dest, prog, log)
        self._downloaded_files.add(os.path.abspath(dest))
        return dest

    def _ensure_sqlite3(self, log):
        if self.use_bundled_sqlite.get() and self._bundled_sqlite and os.path.exists(self._bundled_sqlite):
            h = _sha1_file(self._bundled_sqlite)
            if h != SQLITE3_SHA1:
                raise RuntimeError(t("sq_emb_bad"))
            log(t("sq_emb_use", self._bundled_sqlite))
            return self._bundled_sqlite
        p = self.sqlite3.get().strip()
        if p and os.path.exists(p):
            h = _sha1_file(p)
            if h != SQLITE3_SHA1:
                log(t("sq_sel_bad1", h))
                log(t("sq_sel_bad2"))
            else:
                log(t("sq_sel_ok"))
            return p
        # try auto-discover in common places
        found = find_bundled_sqlite3()
        if found:
            self._bundled_sqlite = found
            log(t("sq_auto", found))
            return found
        raise RuntimeError(t("sq_missing"))

    def _selected_modules(self):
        selected = [name for name, var in self.module_vars.items() if var.get()]
        selected += [m for m in ALWAYS_MODULES if m not in selected]
        if self.factory_reset.get():
            selected.append("factory-reset")
        return selected

    def _validate_inputs(self, for_build=True):
        auto = self.auto_download.get()
        flex = "" if auto else self.flex.get().strip()     # en modo automatico se ignoran rutas viejas
        mx5 = "" if auto else self.mx5.get().strip()
        sqlite3 = self.sqlite3.get().strip()
        out = self.out.get().strip() or _app_dir()
        selected = self._selected_modules()
        if not [m for m in selected if m not in OPTION_MODULES]:
            raise RuntimeError(t("v_nomod"))

        if "dev" in selected and not self._dev_ok:
            raise RuntimeError(t("v_dev"))

        ssh_pubkey = None
        if "ssh-key" in selected:
            p = self.ssh_pub.get().strip()
            if not p or not os.path.exists(p):
                raise RuntimeError(t("v_ssh_none"))
            txt = open(p, encoding="utf-8", errors="ignore").read().strip()
            if "PRIVATE KEY" in txt:
                raise RuntimeError(t("v_ssh_private"))
            if not txt:
                raise RuntimeError(t("v_ssh_empty"))
            ssh_pubkey = txt

        # for_build: allow missing flex/mx5 when auto_download is on (resolved later)
        if for_build:
            if (not flex or not os.path.exists(flex)) and not self.auto_download.get():
                raise RuntimeError(t("v_flex"))
            if (not mx5 or not os.path.exists(mx5)) and not self.auto_download.get():
                raise RuntimeError(t("v_mx5"))
            if "diag" in selected:
                has_bundled = self.use_bundled_sqlite.get() and self._bundled_sqlite and os.path.exists(self._bundled_sqlite)
                has_manual = sqlite3 and os.path.exists(sqlite3)
                if not has_bundled and not has_manual and not find_bundled_sqlite3():
                    raise RuntimeError(t("v_diag"))

        return {
            "flex": flex,
            "mx5": mx5,
            "sqlite3": sqlite3,
            "out": out,
            "selected": selected,
            "ssh_pubkey": ssh_pubkey,
            "net_mode": self.net_mode.get(),
        }

    def check_modules(self):
        if self.busy:
            return
        self.log.config(state="normal"); self.log.delete("1.0", "end"); self.log.config(state="disabled")
        self.set_busy(True, t("checking"))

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
                log(t("chk_log", len(mods), names))
                log("[info] NexusCore %s (API %s)" % (getattr(nx, "VERSION", "?"), getattr(nx, "API_VERSION", "?")))
                self.q.put(("done", (True, t("chk_ok"))))
            except Exception as e:
                self.q.put(("log", "ERROR: %s" % e))
                self.q.put(("done", (False, t("chk_fail"))))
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
        if "factory-reset" in selected:
            warn_lines.append(t("w_reset"))
        if "evil-gates" in selected:
            warn_lines.append(t("w_evil"))
        beta_sel = [n for n in selected if is_beta(n)]
        if beta_sel:
            warn_lines.append(t("w_beta", ", ".join(beta_sel)))
        if self.auto_download.get() and ((not cfg["flex"] or not os.path.exists(cfg["flex"])) or (not cfg["mx5"] or not os.path.exists(cfg["mx5"]))):
            warn_lines.append(t("w_dl"))

        msg = t("c_head") + ", ".join(selected)
        msg += t("c_out") + os.path.join(cfg["out"], "FirmwareUpdater")
        if warn_lines:
            msg += t("c_warn") + "\n".join(warn_lines)
        msg += t("c_tail")
        if not messagebox.askyesno("Renexus", msg):
            return

        self.log.config(state="normal"); self.log.delete("1.0", "end"); self.log.config(state="disabled")
        self.set_busy(True, t("preparing"))

        def work():
            try:
                def log(msg): self.q.put(("log", msg))
                def prog(got, total): self.q.put(("prog", (got, total)))

                flex_src = self._ensure_firmware_file("Flex Prime 5.2.0", cfg["flex"], URL_FLEX, "HeadRush_Flex_Prime_5.2.0_Win.zip", log, prog)
                mx5_src = self._ensure_firmware_file("MX5 2.7 (Win)", cfg["mx5"], URL_MX5, "HeadRush_MX5_2.7_Win.zip", log, prog)
                self.q.put(("prog_done", None))

                prep_dir = os.path.join(cfg["out"], "_trabajo", "descargas")
                flex = prepare_firmware_source(flex_src, os.path.join(prep_dir, "flex"), log)
                mac_work = os.path.join(prep_dir, "mac")
                mac_tpl = macapp.find_template(mx5_src, os.path.join(mac_work, "mx5")) if os.path.exists(mx5_src) else None
                if sys.platform == "darwin" and not mac_tpl:
                    raise RuntimeError(t("mac_need_app"))
                mx5 = os.path.join(mac_tpl, macapp.RES) if mac_tpl else prepare_firmware_source(mx5_src, os.path.join(prep_dir, "mx5"), log)
                flex_app = macapp.find_template(flex_src, os.path.join(mac_work, "flex")) if os.path.exists(flex_src) else None
                if flex_app:
                    flex = os.path.join(flex_app, macapp.RES)

                log(t("nx_loading"))
                nx = locate_nexuscore(log)
                B, mods = load_modules(nx)
                sel = set(cfg["selected"])
                mods = [m for m in mods if m[1] in sel]
                missing = sel - {m[1] for m in mods}
                if missing:
                    raise RuntimeError(t("mods_missing", ", ".join(sorted(missing))))
                log(t("log_mods", ", ".join(m[1] for m in mods)))
                log(t("log_check"))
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
                if "nexusnet" in sel:
                    params["net_mode"] = cfg["net_mode"]

                pkg = {
                    "folder": "FirmwareUpdater",
                    "config": os.path.join(ASSETS_DIR, "Config.json"),
                    "background": os.path.join(ASSETS_DIR, "Background.png"),
                }
                for k in ("config", "background"):
                    if not os.path.exists(pkg[k]):
                        raise RuntimeError(t("asset_missing", pkg[k]))

                log(t("build_start"))
                log("[info] Flex: %s" % flex)
                log("[info] MX5 : %s" % mx5)
                log("[info] Out : %s" % cfg["out"])

                stage = stage_modules(sorted(sel))
                cfg_dir = tempfile.mkdtemp(prefix="renexus_cfg_")
                try:
                    pkg["config"] = write_versioned_config(pkg["config"], cfg_dir, VERSION)
                    dst, rep = B.build(flex, mx5, cfg["out"], [stage], params, package=None if mac_tpl else pkg)
                    if mac_tpl:
                        splash.apply(dst, os.path.join(ASSETS_DIR, "splash_mx5.bgra.xz"), cfg["out"], rep)
                        app, zp, avisos = macapp.make_app(mac_tpl, cfg["out"], dst, pkg["config"], pkg["background"], log)
                        rep["avisos"] = (rep.get("avisos") or []) + avisos
                        dst = app
                finally:
                    shutil.rmtree(stage, ignore_errors=True)
                    shutil.rmtree(cfg_dir, ignore_errors=True)
                if not mac_tpl:
                    splash.apply(dst, os.path.join(ASSETS_DIR, "splash_mx5.bgra.xz"), cfg["out"], rep)
                log(t("splash_done"))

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
                            log(t("dl_removed", os.path.basename(pth)))
                        part = pth + ".part"
                        if os.path.exists(part):
                            os.remove(part)
                    except Exception as ce:
                        log(t("dl_rm_fail", pth, ce))
                # limpiar carpetas de extraccion temporales
                try:
                    prep_root = os.path.join(cfg["out"], "_trabajo", "descargas")
                    if os.path.isdir(prep_root):
                        shutil.rmtree(prep_root, ignore_errors=True)
                        log(t("tmp_removed"))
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
                log(t("done_line", dst))
                sha = ((rep or {}).get("salida") or {}).get("Update.img_sha256")
                if sha:
                    log("[OK] Update.img sha256: %s" % sha)
                for w in (rep or {}).get("avisos", []) or []:
                    log(t("warn_item", w))
                log("")
                if mac_tpl:
                    log(t("next_mac"))
                else:
                    log(t("next1"))
                    log(t("next2"))
                self.q.put(("done", (True, t("gen_ok", dst))))
            except Exception as e:
                self.q.put(("log", "ERROR: %s" % e))
                self.q.put(("done", (False, t("gen_fail"))))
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

    app.log_write(t("m_base", BASE_DIR))
    app.log_write(t("m_mods", MODULES_DIR))
    lock = read_lock()
    if lock:
        app.log_write(t("m_lock", lock.get("nexuscore", "?"), lock.get("api", "?")))
    if app._bundled_sqlite:
        app.log_write(t("m_sq", app._bundled_sqlite))
    else:
        app.log_write(t("m_nosq"))
    app.log_write(t("m_hint"))
    app.mainloop()
    return 0
