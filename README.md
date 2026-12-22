# Renexus 0.3.0 (MX5) - Guia general

> **Proyecto no oficial. Usalo bajo tu propio riesgo.**
> Modificar firmware puede dejar el equipo inservible. Lee tambien `docs/ESTADO.md` y `docs/VOLVER_A_2.7.md` antes de instalar nada.

Renexus es un conjunto de herramientas para **construir un paquete de actualizacion personalizado** para HeadRush MX5, basado en:

- **Base del sistema:** rootfs de HeadRush Flex Prime **5.2.0** (HG12)
- **Contenedor/firmware objetivo:** HeadRush MX5 **2.7** (HG04)
- **Nucleo de construccion:** NexusCore (fijado por `nexuscore.lock`)

Esta version (0.3.0) reproduce la linea base **MX5 B 0.8.1** mediante modulos. No incluye firmware ni binarios propietarios: tu aportas los updaters oficiales y el `sqlite3` ARM requerido por el modulo `diag`.

---

## Que hace Renexus

Renexus toma:

1. El updater/imagen de **Flex Prime 5.2.0** (fuente del rootfs 5.2.0)
2. El updater/imagen de **MX5 2.7** (contenedor FIT/firmware MX5)
3. Los modulos de `modules/`
4. Parametros (por ejemplo `sqlite3` y opcionalmente tu clave SSH publica)

Y genera una carpeta de salida:

```text
FirmwareUpdater/
  FirmwareUpdater.exe      (si el MX5 se aporto como updater .exe/.zip Win)
  libusb-1.0.dll           (si el MX5 se aporto como updater .exe/.zip Win)
  Update.img               (imagen generada)
  Config.json
  Background.png
construccion.json          (reporte: operaciones/hashes)
```

Esa carpeta se usa con la MX5 en **modo actualizacion** (igual que un updater normal de HeadRush).

### Importante sobre el paquete
- Si aportas el updater MX5 como **.exe/.zip** de Windows, NexusCore puede copiar `FirmwareUpdater.exe` y `libusb-1.0.dll` al paquete.
- Si aportas solo un `Update.img` suelto de MX5, la imagen se genera igual, pero pueden faltar `FirmwareUpdater.exe` y `libusb-1.0.dll`.

---

## Contenido del repositorio

- `renexus/` - CLI de Renexus (`python -m renexus ...`)
- `renexus_menu/` + `run_renexus_menu.py` + `build_menu_exe.bat` - menu grafico (GUI) y script para compilar el EXE del menu
- `modules/` - modulos que se aplican a la imagen
- `assets/` - `Config.json` y `Background.png` para el paquete final
- `docs/` - estado, modulos y guia para volver a 2.7
- `tools/` - herramientas auxiliares (HR Rescue, diagnostico NCM, respaldo, etc.)
- `nexuscore.lock` - version/API de NexusCore requerida

---

## Requisitos

### Para usar Renexus (CLI o GUI)
- Windows 10/11 (probado; el proyecto tambien menciona Python 3.10+)
- Python **3.10+** (recomendado 3.12, probado 3.12/3.13)
- **tkinter** instalado (necesario para la GUI/menu)
- NexusCore disponible:
  - carpeta hermana `../nexuscore`, o
  - instalado en Python, o
  - variable de entorno `NEXUSCORE_PATH`
- Espacio/RAM: la compresion final tarda varios minutos y puede usar ~1 GB de RAM libre

### Archivos que debes aportar (no incluidos)
- Updater/imagen **Flex Prime 5.2.0** (Windows)
- Updater/imagen **MX5 2.7** (Windows recomendado para obtener exe/dll)
- `sqlite3` **ARM estatico** (requerido por el modulo `diag`)

### Enlaces oficiales (firmware)
- Flex Prime 5.2.0 (Win):  
  `https://cdn.inmusicbrands.com/Software/SGEE/52/HeadRush%20Flex%20Prime%205.2.0%20Firmware%20Updater%20-%20Win.exe.zip`
- MX5 2.7 (Win):  
  `https://cdn.inmusicbrands.com/HeadRush/FW/Aug24_Firmware_Updates/MX5%20v2.7/Windows%20Updater/HeadRush%20MX5%202.7%20Firmware%20Updater%20-%20Win.exe.zip`

> La GUI del menu puede descargar estos archivos automaticamente si faltan.

---

## Opcion A: Usar el EXE final del menu (recomendado para usuarios)

El EXE del menu es `Renexus_Menu.exe` (GUI). Sirve para construir el paquete `FirmwareUpdater/` sin usar linea de comandos.

### Que puedes hacer en el menu
- Seleccionar manualmente los archivos de Flex 5.2.0 y MX5 2.7 (`.zip`, `.exe` o `Update.img`)
- Descargar automaticamente los firmwares oficiales (botones "Descargar" o descarga automatica al generar)
- Seleccionar/usar `sqlite3` ARM integrado (si el exe lo incluye) o elegirlo manualmente
- Elegir que modulos incluir (todos marcados por defecto)
- Agregar opcionalmente tu clave SSH publica (`.pub`) para el modulo `ssh-key`
- Verificar choques entre modulos (`check`)
- Generar el paquete final (`FirmwareUpdater/`)

### Pasos (EXE)
1. Abre `Renexus_Menu.exe`.
2. En **Archivos de origen**:
   - deja activada la descarga automatica, o selecciona los ZIP/EXE/IMG manualmente.
   - para `sqlite3`, usa el integrado (si aparece) o selecciona el binario ARM manualmente.
3. En **Modulos**, deja los predeterminados (recomendado para reproducir 0.8.1) o ajusta segun necesites.
4. (Opcional) En **Clave SSH publica**, marca la opcion y selecciona tu archivo `.pub` (nunca la privada).
5. Elige la carpeta de salida.
6. Pulsa **"Verificar modulos (check)"** (opcional, recomendado).
7. Pulsa **"Generar paquete (FirmwareUpdater)"**.
8. Al terminar, abre la carpeta de salida y ejecuta `FirmwareUpdater.exe` con la MX5 en modo actualizacion.

### Notas del menu
- Si descargas ZIPs oficiales, el menu los extrae y detecta automaticamente el `Update.img` o el updater `.exe` interno.
- Si falta `sqlite3` y el modulo `diag` esta seleccionado, la generacion fallara (o te pedira el archivo).
- Si marcas `ssh-key` pero no das una `.pub`, el build puede continuar sin parametro SSH (se muestra aviso).

---

## Opcion B: Construir el EXE del menu (`build_menu_exe.bat`)

Usa esto si quieres generar tu propio `Renexus_Menu.exe`.

### Archivos necesarios (ya incluidos en esta carpeta)
- `build_menu_exe.bat`
- `run_renexus_menu.py`
- `renexus_menu/` (`__init__.py`, `gui.py`)

### Pasos para compilar
1. Asegurate de estar en la **raiz del repo Renexus** (donde estan `renexus/`, `modules/`, `assets/`, `nexuscore.lock`).
2. Ten Python 3.10+ instalado (recomendado 3.12) con **tkinter**.
   - En el instalador de Python para Windows marca: **"tcl/tk and IDLE"** y **"Add python.exe to PATH"**.
3. (Recomendado) Ten NexusCore como carpeta hermana:
   - `../nexuscore/nexuscore/__init__.py`
4. (Recomendado para integrar sqlite3 en el EXE) coloca el binario ARM valido en:
   - `assets/sqlite3` (preferido), o
   - `tools/sqlite3`
5. Ejecuta `build_menu_exe.bat` (doble clic o desde CMD).
6. Si todo sale bien, el resultado queda en:
   - `dist\Renexus_Menu.exe`

### Que hace el BAT
- Detecta Python (`py -3.12`, `py -3` o `python`)
- Verifica `tkinter` (e intenta `pip install tk` como ayuda; en Windows puede no ser suficiente)
- Crea `.venv` e instala `pip` + `pyinstaller`
- Incluye `nexuscore` si esta en `../nexuscore`
- Incluye `assets/sqlite3` o `tools/sqlite3` si existe
- Empaqueta la GUI con PyInstaller (`--onefile --windowed`)

### Si el BAT "se cierra solo"
El BAT ahora deja la ventana abierta con `pause` en error/fin. Causas comunes:
- Python no esta en PATH
- Python instalado sin `tcl/tk and IDLE` (falta tkinter)
- Ejecutaste el BAT fuera de la raiz del repo
- Falta `nexuscore` o hay un problema instalando dependencias (PyInstaller)

---

## Opcion C: Usar Renexus por linea de comandos (CLI)

### 1) Verificar choques de modulos
```bat
python -m renexus check
```

### 2) Construir el paquete
```bat
python -m renexus build --flex "RUTA\Flex Prime 5.2.0...exe|Update.img" --mx5 "RUTA\MX5 2.7...exe|Update.img" --out salida --sqlite3 "RUTA\sqlite3"
```

Con clave SSH publica (opcional):
```bat
python -m renexus build --flex "RUTA\Flex.zip|exe|img" --mx5 "RUTA\MX5.zip|exe|img" --out salida --sqlite3 "RUTA\sqlite3" --ssh-pubkey "C:\Users\TUUSUARIO\.ssh\id_ed25519.pub"
```

### Notas CLI
- `--sqlite3` es requerido por el modulo `diag` (el CLI actual siempre lo pide).
- `--ssh-pubkey` debe ser una clave **publica** (`.pub`). Nunca uses la privada.
- El build usa NexusCore y valida compatibilidad con `nexuscore.lock`.

---

## Modulos integrados (que hace cada uno)

### `nexusnet` (red USB MX5)
**Objetivo:** habilitar red USB en la MX5 para acceso por cable.

- Modos/protocolos USB de red: **RNDIS / ECM / NCM / auto** (segun script)
- IPs: `192.168.7.1` y `192.168.137.2`
- DHCP opcional
- Log persistente
- Instala:
  - `/usr/Evil/Scripts/mx5net-usb.sh`
  - `/usr/Evil/Scripts/mx5net-dhcp.script`
  - `/usr/lib/systemd/system/mx5net.service` (+ enable)
  - `/etc/NetworkManager/conf.d/90-mx5-usbnet.conf`
- Engancha scripts USB de Evil:
  - `usb-otg-audio-start.sh`
  - `usb-otg-audio-stop.sh`
  - `setup-mass-storage.sh`
  - `remove-mass-storage.sh`

Uso tipico: acceso por red USB para diagnostico/soporte y herramientas externas.

### `diag` (diagnostico y respaldo basico)
**Objetivo:** herramientas de diagnostico de solo lectura y copia de seguridad de `evil.db`.

- Instala binario `sqlite3` ARM (aportado por el usuario) en `/usr/bin/sqlite3`
- Verifica el `sqlite3` por SHA1 esperado (`de835699d712c564a69c135e7cbeefa132c5db2d`)
- Instala scripts:
  - `mx5-backup-evildb`
  - `mx5-diag-dump`
  - `mx5-diag-ext`
  - `mx5-diag-log`
- Instala y habilita servicios systemd correspondientes
- Hace copia de seguridad de `evil.db` al arrancar (segun modulo)

Uso tipico: recopilar estado del sistema/servicios/logs y conservar backup de base de datos.

### `evil-gates` (parches de compuertas de Evil 5.2 en MX5)
**Objetivo:** aplicar parches binarios especificos en `/usr/Evil/Evil`.

- Parches de bytes verificados por **SHA256 del original** (definidos en `patches.json`)
- Cambios declarados (segun metadata):
  - red (`isConnected`)
  - `isWindows`
  - acceso al menu DEV
  - invalidacion de 3 unidades QV4 precompiladas
- No contiene el binario de Evil; solo aplica offsets/bytes esperados

Nota: esta agrupado en un solo modulo porque no esta asignado con certeza que byte QV4 corresponde a cada parche QML.

### `dns-no-dnssec` (compatibilidad de red/DNS)
**Objetivo:** evitar fallos de resolucion en escenarios como conexion compartida de Windows.

- Reemplaza `/etc/systemd/resolved.conf` con:
  - `DNSSEC=no`
  - `DNSOverTLS=no`

Motivo: en algunos entornos (ej. compartir internet desde Windows) DNSSEC/DoT puede causar problemas (HR Cloud colgado).

### `ssh-key` (clave publica SSH)
**Objetivo:** agregar tu clave publica para acceso SSH.

- Parametro opcional: `ssh_pubkey` (contenido de la clave publica)
- Escribe/append en `/root/.ssh/authorized_keys`
- Valida formato basico (debe parecer clave publica OpenSSH; rechaza clave privada)

**Seguridad:** nunca uses ni compartas tu clave privada (`id_rsa`, etc.). Solo la `.pub`.

---

## HR Rescue (herramienta incluida en `tools/hr-rescue`)

`HR Rescue` es una herramienta aparte (GUI/CLI) para **generar un `Update.img` de rescate** basado en firmware 2.7 oficial o un archivo propio.

### Para que sirve
- Recuperar casos donde al volver de 5.x a 2.7 la unidad queda colgada por datos incompatibles.
- Generar imagen de rescate con opciones de limpieza y/o red de diagnostico.

### Funciones principales
- **A. Volver v3 (wipe de datos)**
  - Borra el contenido de la particion de datos en el primer arranque (presets, DB, `usb.img`, restos de 5.x)
  - Permite restaurar tu `evil.db` despues del borrado (si la proporcionas)
  - Si falla la restauracion, conserva la DB de fabrica
- **B. Red USB de diagnostico + consola**
  - RNDIS (Windows 10), NCM (Windows 11), ECM (macOS)
  - IP de la pedalera: `192.168.7.1/24`
  - Consola root por puerto `2323` (sin contrasena, solo por USB)
  - No hay SSH en 2.7
  - Modo rescate por defecto: Evil no arranca (pantalla en logo, esperado)
- **Validacion de imagen generada**
  - Verifica estructura FIT/hashes/ext4/scripts/archivos clave, etc.
  - Genera reporte (incluye `VALIDACION.txt` en flujo de build)
- **Consola de diagnostico**
  - Ejecuta comandos sugeridos o interactivos
  - Puede enviar `reboot loader` (reiniciar en modo actualizacion)

### Como usar HR Rescue
GUI:
```bat
python -m hrrescue
```

CLI (ejemplos):
```bat
python -m hrrescue build --model pedalboard --wipe --yes --db evil.db --net ncm
python -m hrrescue build --src MiUpdate.img --net rndis
python -m hrrescue validate Update.img
python -m hrrescue console --suggested
python -m hrrescue console --reboot-loader
```

### Compilar HR Rescue a EXE
En `tools/hr-rescue/`:
```bat
build_exe.bat
```
Genera `dist\HR_Rescue.exe`.

### Advertencias HR Rescue (importante)
- No todo esta probado en hardware en todos los modelos.
- Gigboard **no tiene modo recuperacion con pedales**.
- `--wipe` borra datos (irreversible).
- Antes de usar consola: configurar IP fija del PC `192.168.7.2/24` en la interfaz USB de la pedalera.

---

## Flujo recomendado (MX5, Renexus)

1. Lee `docs/ESTADO.md` y `docs/VOLVER_A_2.7.md`.
2. Consigue NexusCore compatible (`nexuscore.lock`).
3. Consigue los updaters oficiales Flex 5.2.0 y MX5 2.7 (Win).
4. Consigue el `sqlite3` ARM correcto para `diag` (o integralo en `assets/sqlite3`).
5. Genera el paquete con el menu (`Renexus_Menu.exe`) o CLI.
6. Revisa avisos/salida (`construccion.json`).
7. Instala con `FirmwareUpdater.exe` en modo actualizacion MX5.

---

## Solucion de problemas rapidos

- **"No encuentro NexusCore"**: coloca `../nexuscore` o define `NEXUSCORE_PATH`.
- **"NexusCore ... no cumple nexuscore.lock"**: usa la version compatible indicada en `nexuscore.lock`.
- **"tkinter no esta disponible"**: reinstala Python en Windows marcando `tcl/tk and IDLE`.
- **Falla el modulo `diag` por sqlite3**: el binario no coincide con el SHA1 esperado o no es el correcto.
- **Falta `FirmwareUpdater.exe` en salida**: aportaste MX5 como `Update.img` suelto; usa el updater `.exe/.zip` de MX5.
- **Build lento / mucha RAM**: normal por compresion xz (puede tardar varios minutos y usar ~1 GB).

---

## Creditos y licencias

- Renexus / NexusCore / herramientas del proyecto: ver archivos de licencia y notas del repositorio.
- HR Rescue usa modulos de `HR.FORGE.PATCHER` (TicT4x, MIT) segun su README.
- Terceros: ver `THIRD_PARTY_LICENSES.md`.

---

## Nota legal / seguridad

Este proyecto no es oficial de HeadRush/inMusic. No se distribuye firmware propietario. Antes de usar cualquier imagen generada, haz respaldos y entiende el riesgo de recuperacion de tu modelo.
