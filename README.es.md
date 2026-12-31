<p align="center">
  <img src="assets/LockScreenLogo.png" alt="Project Renexus" width="740">
</p>

# Renexus 1.0.2 — Constructor de paquetes personalizados para dispositivos HeadRush.
_Instala el firmware 5.2 en tus dispositivos HR legacy_

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-orange.svg)](LICENSE)
[![Platform: READY](https://img.shields.io/badge/MODELS%20READY-%20MX5-green
)](#)
[![Platform: ON-BETA](https://img.shields.io/badge/MODELS%20ON%20BETA-%20Pedalboarnd%20%26%20Gigboard-red
)](#)
[![Release: v1.0.3](https://img.shields.io/badge/Version-%201.0.3%20DocMAC%20Update-blue
)]()

[English](README.md) | [Português](README.pt-BR.md) | **Español**

**Renexus 1.0.2** construye un paquete de actualización personalizado para **dispositivos HeadRush de generaciones anteriores**, utilizando el rootfs de **Flex Prime 5.2.0**, el contenedor **MX5 2.7** y **NexusCore** (versión fijada en `nexuscore.lock`).

> **[☕Donaciones](https://buymeacoffee.com/johnstarcz).** ReNexus siempre sera un proyecto abierto en mejora continua para incluir nuevas funciones mediante el sistema de Modulos, si deseas ayudar a expandir este sistema, considera donar para poder continuar con el desarrollo.

> **Warning.** Unofficial firmware, not affiliated with HeadRush/inMusic. Flashing modified firmware is at your own risk and may void your warranty. To go back to stock, flash a 2.7 updater generated with HR recovery.

---

### ¿Cómo descargar el proyecto? (Releases)

Para instalar el mod en tu pedalera solo debes descargar el programa ReNexus Menu para poder generar la actualización:

| Archivo | Descripción | Descarga Directa |
| :--- | :--- | :--- |
| **ReNexus Menu** | Versión para Windows
| **ReNexus Menu** | Versión para MacOS
| **HR Rescue** | Herramienta de reparación para restaurar al estado de fabrica tras cualquier fallo o para volver a la 2.7 tras instalar ReNexus | [Descargar](https://github.com/SiulGalvan/Headrush-Forge-Patcher/releases/download/v1.0/MX_FORGE_PATCHER_V1.exe) |

---

## Instalación
1 - Descarga ReNexus Menu ya sea para Windows o Mac

2 - Ejectuar ReNexus Menu y seleccionar "Generar Paquete"

3 - Esperar a que termine el proceso de generación del paquete de actualizacion, normalmente demora de 4 a 5 minutos dependiendo las capacidades del pc

4 - Una vez terminado, seleccionar "Abrir carpeta de Salida"

5 - Ejectuar FirmwareUpdater (Este deberia salir con un fondo con el nombre del proyecto)

6 - Conectar su dispositivo Headrush en modo de actualización de Firmware

7 - Instalar la actualización

8 - Felicidades, ya ha instalado ReNexus, el primer boot puede demorar hasta 3m por la creación de los archivos nuevos del sistema

El resultado incluye `FirmwareUpdater/` con `Update.img`, `Config.json` y `Background.png`, además de `construccion.json` (operaciones y hashes).

---

## DESCARGO DE RESPONSABILIDAD

Al utilizar esta modificación, aceptas que lo haces bajo tu propia responsabilidad. Por lo tanto, no me responsabilizo por posibles daños, incluidos daños permanentes, que pudieran ocasionarse en los dispositivos como consecuencia de su instalación o utilización.

---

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

---

## Funciones / Módulos para uso común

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

**Selección manual:** también se puede elegir el protocolo editando el archivo `mx5net.mode`, situado en el directorio raíz del dispositivo.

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

### evil-gates

Parches binarios para `/usr/Evil/Evil`, verificados mediante el SHA256 original y los desplazamientos de `patches.json`: `isConnected`, `isWindows`

### `dns-no-dnssec`

Sustituye `/etc/systemd/resolved.conf` con `DNSSEC=no` y `DNSOverTLS=no` para evitar algunos fallos de DNS, por ejemplo al compartir Internet desde Windows.

---

## Módulos Avanzados para desarollo

### `ssh-key`

Añade una clave pública OpenSSH a `/root/.ssh/authorized_keys` mediante `ssh_pubkey`. Comprueba el formato básico y rechaza las claves privadas. Nunca compartas tu clave privada.

### `timesync` (beta)

Ayuda a `systemd-timesyncd` a poner la hora correcta en cuanto la pedalera tiene ruta de red (servidores NTP con respaldo y reintentos automáticos) y, cuando la hora queda validada, detiene el servicio de hora durante el resto de la sesión. No toca el reloj en el arranque ni guarda la hora. Útil cuando el inicio de sesión de HR Cloud se queda cargando por un reloj desfasado. Detalles en `docs/README_timesync.md`.

---

## HR Rescue

**HR Rescue**, es una herramienta GUI/CLI independiente para generar y validar una imagen `Update.img` de rescate a partir del firmware oficial 2.7 o de una imagen proporcionada por el usuario.

- **Volver v3 (`--wipe`)**: borra la partición de datos en el primer arranque (presets, base de datos, `usb.img` y restos de 5.x); puede restaurar un `evil.db` proporcionado y conserva la base de fábrica si falla. **El borrado es irreversible.**
- **Red USB de diagnóstico**: RNDIS (Windows 10), NCM (Windows 11), ECM (macOS); dispositivo `192.168.7.1/24`; consola root sin contraseña por el puerto `2323`, únicamente por USB. En modo de rescate activo, es normal que el motor Evil permanezca en el logotipo mientras se buscan indicios de diagnóstico, sin entrar en un bucle de arranque.
- **Validación**: comprueba la estructura FIT, hashes, ext4, scripts y archivos esenciales; genera `VALIDACION.txt`.
- **Consola**: comandos sugeridos o interactivos y reinicio en modo actualización.

---

## Solución de problemas

| Problema/Preguntas | Comprobación/Respuesta |
|---|---|
| FirmwareUpdater se para al 70% | Asociado a un loop de verificación, cierra el FirmwareUpdater con Task Manager sin desconectar la pedalera y reinicia el proceso de instalación del programa. |
| Puedo cargar mis rigs de la 2.7? | No, los datos de la 2.7 presentan un formato distinto al de la 5.2, su lectura es posible pero causara multiples errores en el sistema |
| Primer boot demora | Comportamiento normal de la instalación, el dispositivo debe crear todos los datos del nuevo firmware |
| Demora en iniciado o apagado del equipo | Comportamiento asociado a NexusDIAG, el mismo esta guardando un logs largo de la ultima sesión, para evitar este problema, instale ReNexus sin el modulo DIAG |
| Puedo instalar ReNexus en Gigboard o PedalBoard? | De momento solo se encuentra disponible para MX5. Gigboard y Pedalboard aun se encuentran en fases de pruebas y desarrollo. |
| Tengo problemas con la conexión mediante ICS | Lamentablemente, cada computadora presenta ajustes distintos, por lo que es imposible asegurar el correcto funcionamiento del ICS en todos los dispositivos. Sin embargo, puede contactarse por otros medios para guiarlo en el diagnostico de las causas que impiden el acceso web |

---

## Reporte de problemas
Algunos problemas generales durante los test ocasionados por los SO ya se han reportado y se han corregido exitosamente, si presentas problemas ligados al uso de nexusnet, revisa `docs/Common Fixes.md`

---

## Créditos
Gracias a todas las personas que probaron la MX5 y que, durante un mes y medio, ayudaron a verificar la estabilidad y el funcionamiento del núcleo y sus módulos.
Gracias también al trabajo de los siguientes repositorios, que inspiraron el desarrollo de este proyecto:

Tertimun, por proporcionar los kernels y la documentación necesarios para comenzar la adaptación a Gigboard y Pedalboard:
[tertiumndatur/linux-kernel-rk3288](https://github.com/tertiumndatur/linux-kernel-rk3288)

TicT4x, por desarrollar Bridge, que permitió recopilar los datos necesarios sobre el hardware de la MX5 antes de comenzar el desarrollo:
[TicT4x/MX-Edit](https://github.com/TicT4x/MX-Edit)
