# HR Rescue 0.2.0 — HeadRush MX5 / Pedalboard / Gigboard (no oficial)

Programa que **genera en tu PC** un `Update.img` de rescate a partir de la firmware 2.7 oficial de inMusic
(se descarga desde su servidor) o de un archivo tuyo (Forge u otro firmware 2.7). No se distribuye ningún
código de HeadRush. Usa los módulos de `HR.FORGE.PATCHER` (editor ext4 en Python puro, extractor 7z, escritor xz,
parser FIT) de TicT4x, licencia MIT (ver `hrrescue/vendor/LICENSE`).

## Qué hace
**A. Volver v3** — en el primer arranque, antes de montar `/etc` y `/var`, BORRA todo el contenido de la partición
de datos (presets, base de datos, `usb.img`, restos de la 5.x). Borra de verdad (no mueve), así que funciona
aunque la partición esté llena (era la causa del cuelgue en el logo al volver de la 5.x a la 2.7). Después runevil
hace su primer arranque limpio y, si lo elegiste, se instala **tu `evil.db`** (va comprimida en el firmware y se
verifica con sha256 en el equipo; si algo falla se conserva la base de fábrica).

**B. Red USB de diagnóstico** — red RNDIS (Win10), NCM (Win11) o ECM (macOS) con la pedalera en `192.168.7.1/24` y una
consola de root **sin contraseña** en el puerto 2323 (solo por el cable USB). **No hay SSH**: la 2.7 no trae `sshd`.
Por defecto activa el *modo rescate*: Evil no arranca (la pantalla queda en el logo; es lo normal).

**Mi propio archivo** — se puede partir de un `Update.img`, carpeta, updater `.exe` o `.zip`.

## Comprobación del archivo generado
Cada generación termina con una validación (resultado en la ventana y en `VALIDACION.txt`):
estructura FIT y tamaño, sha1 de cada imagen, xz íntegro, ext4 con sumas de control, existencia de archivos clave,
cada archivo escrito idéntico al original del programa, hooks de `runevil`, enlaces de systemd, sintaxis `sh -n` de los
scripts, la `evil.db` embebida (sha256 + SQLite), que respecto al original **solo cambien las rutas previstas**
y que no desaparezca ninguna, `e2fsck -fn` si existe, y relectura del archivo escrito en disco.
Botón **Validar un Update.img...** para comprobar cualquier archivo (también sirve para uno ajeno).
Línea de comandos: `python -m hrrescue validate Update.img` (código de salida 3 si no es válido).

## Uso
GUI: `python -m hrrescue` (o `HR_Rescue.exe`). CLI:

    python -m hrrescue build --model pedalboard --wipe --yes --db evil.db --net ncm
    python -m hrrescue build --src MiUpdate.img --net rndis
    python -m hrrescue validate Update.img
    python -m hrrescue console --suggested        # o: console -f comandos.txt   /   console (interactivo)

Para volver al modo actualización de firmware desde el rescate: `python -m hrrescue console --reboot-loader` o el botón
"Reiniciar en modo actualización" (ejecuta `reboot loader`, el mismo comando que usa el menú de la pedalera; **no probado en hardware**).

La consola quita por defecto las líneas con `serial` (el log del kernel puede incluir el número de serie).
Antes: IP fija del PC `192.168.7.2/24` en el adaptador de la pedalera, sin puerta de enlace.

## Compilar el .exe (en Windows con Python 3.12 + tkinter)
`build_exe.bat` → `dist\HR_Rescue.exe`.

## Qué NO está probado
* Nada de esto se probó todavía como paquete completo en hardware, salvo la red USB NCM + consola en una Pedalboard.
  El borrado a mano de los restos de la 5.x sí resolvió el arranque; el borrado automático solo se probó en
  simulación (scripts con el busybox ARM de cada modelo bajo qemu).
* La **descarga desde inMusic** no se pudo probar aquí (sin acceso a su CDN); las URLs y sha1 vienen de HR.FORGE.PATCHER.
  Se probó con los firmware 2.7 oficiales de MX5 (.exe) y Gigboard y con un Pedalboard Forge.
* **Gigboard no tiene modo recuperación con pedales**: si no arranca, no se puede reinstalar así. Úsalo con cuidado.
* El modo rescate quita el enlace que arranca `evil.service` y además corta `runevil` al inicio.
* Las partes de red (configfs, UDC) no se pueden simular: el script es el que funcionó en la Pedalboard (NCM) generalizado
  a RNDIS/ECM; RNDIS y ECM no se probaron con este script.
* Una vez por paquete: reinstalar el mismo archivo tras un reseteo no vuelve a borrar (cada generación trae ID nuevo).
* Si el cuelgue ocurre antes de systemd/USB, la herramienta no puede ayudar.
