<p align="center">
  <img src="assets/LockScreenLogo.png" alt="Project Renexus" width="740">
</p>

# Renexus 1.0.0 — Constructor de paquetes personalizados para dispositivos HeadRush anteriores

[English](README.md) | [Português](README.pt-BR.md) | **Español**

**Renexus 1.0.0** construye un paquete de actualización personalizado para **dispositivos HeadRush de generaciones anteriores**, utilizando el rootfs de **Flex Prime 5.2.0**, el contenedor **MX5 2.7** y **NexusCore** (versión fijada en `nexuscore.lock`).

> **Advertencia:** Proyecto no oficial. Modificar el firmware puede dejar el equipo inservible. Lee `docs/ESTADO.md` y `docs/VOLVER_A_2.7.md`, haz una copia de seguridad y conoce las opciones de recuperación de tu modelo antes de instalar. No se distribuye firmware propietario.

## Resultado generado

El resultado incluye `FirmwareUpdater/` con `Update.img`, `Config.json` y `Background.png`, además de `construccion.json` (operaciones y hashes). Si se proporciona el actualizador de MX5 para Windows (`.exe`/`.zip`), también puede incluir `FirmwareUpdater.exe` y `libusb-1.0.dll`; esos archivos pueden faltar si solo se aporta un `Update.img` independiente.

```text
FirmwareUpdater/
  FirmwareUpdater.exe    (si se aporta el actualizador oficial MX5 de Windows)
  libusb-1.0.dll         (si se aporta el actualizador oficial MX5 de Windows)
  Update.img
  Config.json
  Background.png
construccion.json
```

## Archivos necesarios

- Actualizador o imagen de **Flex Prime 5.2.0**.
- Actualizador o imagen de **MX5 2.7** (preferible `.exe`/`.zip` de Windows).
- Binario **sqlite3 ARM estático** proporcionado por el usuario para el módulo `diag`.

Obtén los actualizadores oficiales o selecciónalos en el menú. La interfaz gráfica puede descargarlos automáticamente.

## Estructura del repositorio

| Ruta | Función |
|---|---|
| `renexus/` | CLI: `python -m renexus` |
| `renexus_menu/`, `run_renexus_menu.py`, `build_menu_exe.bat` | Interfaz gráfica y compilador del EXE |
| `modules/` | Módulos que modifican la imagen |
| `assets/` | `Config.json`, `Background.png` |
| `docs/` | Estado, módulos y regreso a 2.7 |
| `tools/` | HR Rescue, diagnóstico NCM y herramientas de copia de seguridad |
| `nexuscore.lock` | Versión/API de NexusCore requerida |

## Requisitos

- **Windows 10/11** (entorno probado).
- **Python 3.10+**
- **tkinter** para la interfaz gráfica.
- NexusCore instalado, en `../nexuscore` o localizado mediante `NEXUSCORE_PATH`.
- La compresión puede tardar varios minutos y utilizar aproximadamente **1 GB de RAM libre**.

## Opción A: menú gráfico (recomendada)

Abre `Renexus_Menu.exe`. Selecciona los archivos de Flex/MX5 (`.zip`, `.exe`, `Update.img`) o activa la descarga automática. Utiliza el `sqlite3` ARM incluido. Ajusta los módulos (todos seleccionados por defecto), añade opcionalmente una **clave pública SSH** `.pub` para desarrollo, elige la carpeta de salida, pulsa **Verificar módulos** y después **Generar paquete (FirmwareUpdater)**.

El menú extrae los ZIP oficiales y detecta su contenido. Si falta `sqlite3` mientras `diag` está seleccionado, la construcción falla o solicita el archivo. Si se selecciona `ssh-key` sin un `.pub`, puede continuar sin el parámetro SSH y mostrar una advertencia.

## Opción B: compilar el EXE del menú

Desde la raíz del repositorio Renexus, instala Python 3.10+ con **tcl/tk and IDLE** y **Add python.exe to PATH**. Se recomienda disponer de NexusCore en `../nexuscore` y `sqlite3` ARM en `assets/sqlite3` (preferido) o `tools/sqlite3`. Ejecuta `build_menu_exe.bat`; se genera `dist\Renexus_Menu.exe`.

El BAT busca `py -3.12`, `py -3` o `python`, comprueba tkinter, crea `.venv`, instala PyInstaller, incorpora NexusCore y sqlite3 si están disponibles y empaqueta la GUI con `--onefile --windowed`. Si falla, la ventana permanece abierta; comprueba PATH, tkinter, el directorio de trabajo, NexusCore y las dependencias.

## Opción C: línea de comandos

```powershell
python -m renexus check
python -m renexus build --flex "RUTA/Flex.zip" --mx5 "RUTA/MX5.zip" --out salida --sqlite3 "RUTA/sqlite3"
python -m renexus build --flex "RUTA/Flex.zip" --mx5 "RUTA/MX5.zip" --out salida --sqlite3 "RUTA/sqlite3" --ssh-pubkey "RUTA/id_ed25519.pub"
```

`--sqlite3` es obligatorio en la CLI actual para `diag`. `--ssh-pubkey` es opcional y debe apuntar exclusivamente a una **clave pública**. La construcción comprueba la compatibilidad con `nexuscore.lock`.

## Módulos incluidos

### NexusDIAG: herramienta de diagnóstico

Herramienta de diagnóstico y supervisión del hardware que proporciona información detallada sobre el estado operativo del dispositivo.

**Parámetros supervisados:**

* Uso de los núcleos de CPU.
* Estado de la RAM: memoria libre, utilizada y en caché.
* Temperatura de funcionamiento.
* Detección de limitación térmica del rendimiento.
* Detección de desbordamiento de memoria.

### NexusNET: conexión de red por USB

Implementación de conectividad de red USB a través de un ordenador, que permite conectar la pedalera a la red sin necesidad de una interfaz Wi-Fi integrada.

### Modos de compatibilidad

NexusNET admite varios protocolos de conexión para garantizar la compatibilidad con distintos sistemas operativos:

|Protocolo|Compatibilidad prevista|
|:-|:-|
|**RNDIS**|Windows 10 y versiones anteriores|
|**ECM**|macOS y Android (compatibilidad con Android pendiente de pruebas)|
|**NCM**|Windows 11|
|**Automode**|Detección automática del protocolo|

**Automode:** alterna automáticamente entre RNDIS, ECM y NCM hasta recibir una respuesta correcta a un ping. Esto aumenta el tiempo de inicialización, por lo que se recomienda solo si se utiliza el dispositivo con varios sistemas operativos.

**Selección manual:** también se puede elegir el protocolo editando el archivo `nexusnet.mode`, situado en el directorio raíz del dispositivo.

### Modos de conectividad

NexusNET dispone de dos modos de funcionamiento:

**A. Modo sin conexión a Internet**

Establece una conexión local entre el ordenador y la pedalera sin necesidad de Internet. Utiliza la IP `192.168.7.2`.

* Permite acceder al editor web.

**B. Modo con conexión a Internet**

Permite que la pedalera comparta la conexión a Internet del ordenador mediante Conexión compartida a Internet (ICS) de Windows. Utiliza la IP `192.168.137.2`.

* Requiere activar ICS en el ordenador anfitrión.
* Proporciona acceso a servicios y funciones que requieren Internet.

Las funciones disponibles en este modo incluyen:

* Integración con Dropbox.
* Acceso a Tidal.
* Activación de paquetes de batería.
* Acceso a HR Cloud.
* Acceso a TONE3K.

Estas funciones pueden utilizarse desde el editor web o directamente en la pedalera, siempre que siga conectada a un ordenador con acceso a Internet.
### `evil-gates`

Parches binarios para `/usr/Evil/Evil`, verificados mediante el SHA256 original y los desplazamientos de `patches.json`: `isConnected`, `isWindows`, acceso al menú DEV e invalidación de tres unidades QV4. No incluye el binario Evil; no se ha determinado la correspondencia exacta entre los bytes QV4 y los parches QML.

### `dns-no-dnssec`

Sustituye `/etc/systemd/resolved.conf` con `DNSSEC=no` y `DNSOverTLS=no` para evitar algunos fallos de DNS, por ejemplo al compartir Internet desde Windows.

### `ssh-key`

Añade una clave pública OpenSSH a `/root/.ssh/authorized_keys` mediante `ssh_pubkey`. Comprueba el formato básico y rechaza las claves privadas. Nunca compartas tu clave privada.

## HR Rescue

**HR Rescue**, en `tools/hr-rescue`, es una herramienta GUI/CLI independiente para generar y validar una imagen `Update.img` de rescate a partir del firmware oficial 2.7 o de una imagen proporcionada por el usuario.

- **Volver v3 (`--wipe`)**: borra la partición de datos en el primer arranque (presets, base de datos, `usb.img` y restos de 5.x); puede restaurar un `evil.db` proporcionado y conserva la base de fábrica si falla. **El borrado es irreversible.**
- **Red USB de diagnóstico**: RNDIS (Windows 10), NCM (Windows 11), ECM (macOS); dispositivo `192.168.7.1/24`; consola root sin contraseña por el puerto `2323`, únicamente por USB. En modo de rescate activo, es normal que el motor Evil permanezca en el logotipo mientras se buscan indicios de diagnóstico, sin entrar en un bucle de arranque.
- **Validación**: comprueba la estructura FIT, hashes, ext4, scripts y archivos esenciales; genera `VALIDACION.txt`.
- **Consola**: comandos sugeridos o interactivos y reinicio en modo actualización.

```powershell
python -m hrrescue
python -m hrrescue build --model pedalboard --wipe --yes --db evil.db --net ncm
python -m hrrescue build --src MiUpdate.img --net rndis
python -m hrrescue validate Update.img
python -m hrrescue console --suggested
python -m hrrescue console --reboot-loader
```

`tools/hr-rescue/build_exe.bat` → `dist/HR_Rescue.exe`.

**Precaución:** no todas las funciones se han probado en todos los modelos; Gigboard no dispone de recuperación mediante pedales. Antes de utilizar la consola, configura la interfaz USB del ordenador con la IP fija `192.168.7.2/24`.

## Procedimiento recomendado

1. Lee `docs/ESTADO.md` y `docs/VOLVER_A_2.7.md`.
2. Prepara una versión de NexusCore compatible con `nexuscore.lock`.
3. Obtén los actualizadores oficiales Flex 5.2.0 y MX5 2.7 y el `sqlite3` ARM correcto.
4. Genera el paquete mediante el menú o la CLI y revisa `construccion.json`.
5. Utiliza `FirmwareUpdater.exe` con la MX5 en modo actualización.

## Solución de problemas

| Problema | Comprobación |
|---|---|
| No se encuentra NexusCore | Utiliza `../nexuscore` o `NEXUSCORE_PATH`. |
| Incompatibilidad con `nexuscore.lock` | Instala la versión requerida. |
| Falta tkinter | Reinstala Python con **tcl/tk and IDLE**. |
| Falla `diag` | Comprueba el binario ARM y el SHA1. |
| Falta `FirmwareUpdater.exe` | Proporciona el actualizador MX5 `.exe`/`.zip` de Windows. |
| Construcción lenta o consumo elevado de RAM | La compresión xz puede tardar minutos y utilizar ~1 GB. |

## Estado y limitaciones

**Advertencia:** Proyecto no oficial. Modificar el firmware puede dejar el equipo inservible. Lee `docs/ESTADO.md` y `docs/VOLVER_A_2.7.md`, haz una copia de seguridad y conoce las opciones de recuperación de tu modelo antes de instalar. No se distribuye firmware propietario.

## Reporte de problemas
Algunos problemas generales durante los test ocasionados por los SO ya se han reportado y se han corregido exitosamente, si presentas problemas ligados al uso de nexusnet, revisa `docs/Common Fixes.md`

## Aviso legal y de seguridad

**Advertencia:** Proyecto no oficial. Modificar el firmware puede dejar el equipo inservible. Lee `docs/ESTADO.md` y `docs/VOLVER_A_2.7.md`, haz una copia de seguridad y conoce las opciones de recuperación de tu modelo antes de instalar. No se distribuye firmware propietario.

## Créditos
Gracias a todas las personas que probaron la MX5 y que, durante un mes y medio, ayudaron a verificar la estabilidad y el funcionamiento del núcleo y sus módulos.
Gracias también al trabajo de los siguientes repositorios, que inspiraron el desarrollo de este proyecto:

Tertimun, por proporcionar los kernels y la documentación necesarios para comenzar la adaptación a Gigboard y Pedalboard:
[tertiumndatur/linux-kernel-rk3288](https://github.com/tertiumndatur/linux-kernel-rk3288)

TicT4x, por desarrollar Bridge, que permitió recopilar los datos necesarios sobre el hardware de la MX5 antes de comenzar el desarrollo:
[TicT4x/MX-Edit](https://github.com/TicT4x/MX-Edit)
