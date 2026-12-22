# Volver al firmware 2.7 desde ReNexus 0.8.x (MX5)

> ⚠️ No oficial, bajo tu propio riesgo. Esta guía junta lo que se sabe y **dice qué está probado y qué no** en cada paso.
> Nunca copies ni pegues el **número de serie** de tu equipo (aparece en respuestas de MIDI Device Inquiry y en la línea de arranque del kernel);
> nunca pidas ni compartas una **clave SSH privada**.

## 1. Por qué hay que cuidarse: el problema que ya ocurrió
En una **Pedalboard**, instalar el 2.7 sobre datos de la 5.x dejó el equipo en el **logo fijo**. Causa (hallada con un paquete de diagnóstico por red USB):
la **partición de datos interna estaba llena**, porque los paquetes de "volver" *movían* los overlays y datos de la 5.x a una carpeta `pre-2.7-<ID>` en vez de borrarlos.
Mover no libera espacio. Se resolvió **borrando** esos restos por comando y reflasheando el firmware 2.7.

Por qué puede repetirse en MX5: ReNexus 0.8.x **no aísla sus datos**; la 5.x y el 2.7 comparten la partición (overlays de `/etc` y `/var` en `system/*/overlay`, la carpeta
`Evil/`, `usb.img`), y el actualizador **no formatea** esa partición. Es el mismo mecanismo. **No se ha reproducido en MX5**, pero tampoco se ha probado la vuelta desde 0.8.x.

## 2. Qué está probado y qué no
| Paso / herramienta | Estado |
|---|---|
| Modo de actualización por pedales (footswitch 1+2 al encender) en la **MX5** y reflasheo por él | **Probado** en la MX5 del autor (se usó para recuperar pruebas fallidas). |
| Borrar a mano los restos de la 5.x por consola y reflashear el 2.7 | **Probado en una Pedalboard** (resolvió el logo fijo). No probado en MX5. |
| Red USB NCM + consola de root (`tools/diagnostico-ncm`) | **Probada en una Pedalboard** con Windows 11. RNDIS y ECM con este script no se probaron. |
| HR Rescue: borrado automático de la partición de datos al primer arranque | **Solo simulado** (scripts bajo qemu con el busybox de cada modelo). No probado en hardware. |
| HR Rescue: `reboot loader` para volver al modo de actualización desde el rescate | **No probado en hardware.** (Hay un paquete de prueba MX5 B 0.9.0 para comprobarlo en la MX5, pendiente de resultado.) |
| RespaldoEvil (copia del motor/sistema/datos del 2.7 por el Bridge) | **Solo contra un Bridge simulado.** El acceso MIDI de Windows no se probó con la pedalera real. |
| Instalar ReNexus y volver a 2.7 con la partición casi llena | **No probado.** No hay un umbral de espacio libre seguro conocido. |
| `tools/obsoleto/volver-2.7-v2` | **No usar**: es el que movía en vez de borrar y causó el problema. |

Un riesgo que no depende de esta guía: la **Gigboard no tiene modo de recuperación por pedales**; si no arranca, no se puede reinstalar así.

## 3. Antes de instalar ReNexus (lo más importante)
1. Guarda el actualizador oficial de la **MX5 2.7** (el `Update.img` interno debe tener sha1 `82b5639ceaba94d3c07b8880694d5de2e21b9f43`). Es tu camino de vuelta.
2. Copia tu `evil.db` y el contenido de USB Transfer (modo disco). Los datos del 2.7 no son compatibles con la 5.x (al instalar la 5.x hace falta reseteo de fábrica), así que **guarda tu copia del 2.7 para la vuelta**. No hay prueba de que la base de la 5.x funcione en el 2.7; los paquetes de vuelta solo instalaban la copia del 2.7 o la base de fábrica.
   - Si tu firmware actual es un 2.7 con Bridge (Forge 0.6+), `tools/respaldo-evil` copia motor, sistema y datos (ver su `LEEME.md`, incluidas sus limitaciones). Es el programa del lado 2.7: en una 0.8.x no hay Bridge.
   - El módulo `diag` de ReNexus, en el primer arranque, copia `evil.db` a `/data/Evil/backup_pre_fw/evil.db` (con `SHA256.txt`). Copia lo que haya en ese momento y no lo pisa después; no está verificado que sea la base del 2.7 sin tocar por la 5.x. Es solo una red de seguridad: **cópiala a tu PC** antes de volver.
3. Comprueba el espacio libre de la partición de datos y apunta el resultado (solo lectura). Con ReNexus ya instalado, desde PowerShell (comillas simples, sin comillas dobles dentro):
   `ssh -i mx5_ed25519 root@192.168.137.2 'df -h /media/az01-internal; du -sh /media/az01-internal/* 2>/dev/null'`
   (usa `192.168.7.1` si tu modo de red no es el de conexión compartida de Windows). Si la ruta no existe, mira cómo se llama la partición con `mount | grep az01`.
4. Ten claro que el modo de actualización por pedales **reinstala el firmware, pero no formatea los datos**.

## 4. Volver al 2.7: elige una ruta
Antes de empezar: MX5 conectada a la corriente y por USB; no apagues ni desconectes durante el flasheo.

### Ruta A — la más sencilla (intenta primero; sin garantía)
1. Pon la MX5 en modo de actualización (footswitch 1+2 al encender).
2. Ejecuta el actualizador oficial del 2.7 y espera a que termine.
3. Si arranca: haz **reseteo de fábrica desde la propia pedalera**, para evitar conflictos de archivos, y restaura tu copia de `evil.db` si la tienes.
4. Si se queda en el **logo fijo** (como en la Pedalboard), no insistas: pasa a la ruta B o C.

### Ruta B — borrar los restos por consola (la que funcionó en la Pedalboard)
1. Genera un paquete de diagnóstico del 2.7 con `tools/diagnostico-ncm/armar_diag.py` (ver `tools/README.md`). Deja una red USB NCM y una consola de root en `192.168.7.1:2323` y **no arranca Evil** (la pantalla queda en el logo; es normal). Ojo: está escrito para la **Pedalboard** (los textos del `Config.json` lo dicen; las anclas de `runevil` que usa son las mismas en MX5, Gigboard y Pedalboard, pero en MX5 no se probó). Alternativa: HR Rescue sin `--wipe` y con `--net` (ruta C) da la misma consola.
2. Flashéalo por modo de actualización. En el PC, fija en el adaptador de la pedalera `192.168.7.2/24`, **sin puerta de enlace**.
3. Entra con `python tools/diagnostico-ncm/diag_shell.py` (interactivo) o `diag_shell.py "ls /media/az01-internal"`. Revisa el espacio con `df -h /media/az01-internal`.
4. **Borra** (no muevas) lo que dejó la 5.x. Los paquetes antiguos de vuelta *movían* estos elementos, que son por tanto los candidatos a borrar: los overlays de sistema (`/media/az01-internal/system/etc/overlay`, `etc/.work`, `var/overlay`, `var/.work`), el contenido de `Evil/` (salvo `usb_mnt`), `usb.img`, `new_usb_flag` y cualquier carpeta `pre-2.7-*`. La lista exacta que se borró en la Pedalboard la ejecutó otra instancia de Claude y no la tengo. **Mira primero** con `ls` y `du -sh`: no hay una lista verificada para MX5.
5. Reflashea el 2.7 normal (actualizador oficial) y haz el reseteo de fábrica desde la pedalera.

### Ruta C — HR Rescue (borrado total automático; no probado en hardware)
`tools/hr-rescue` genera en tu PC un `Update.img` a partir del 2.7 oficial (o de uno tuyo) que **borra todo el contenido de la partición de datos** en el primer arranque,
antes de montar `/etc` y `/var`, y luego instala tu `evil.db` (verificada por sha256; si falla se conserva la de fábrica). Borra también todo lo que tengas en `usb.img`: haz copia antes.
Uso y validación del archivo generado: `tools/hr-rescue/README.md`. Tras arrancar, haz el reseteo de fábrica desde la pedalera.

## 5. Si algo sale mal
- **Logo fijo**: ruta B o C. No es un fallo del hardware; la causa conocida es la partición llena.
- **No arranca ni entra en el logo**: prueba el modo de actualización por pedales y reflashea el 2.7 oficial. El bootloader nunca se escribe con estas herramientas.
- **La consola no responde**: revisa que el adaptador de red de la pedalera tenga `192.168.7.2/24`. En Windows 10 usa RNDIS; en Windows 11, NCM; en macOS, ECM.
- Si necesitas mandar logs, filtra siempre: `| grep -vi serial`, y avisa de que la línea de arranque del kernel puede contener el número de serie.

## 6. Qué falta (no incluido en esta versión)
- Aislar los datos de la 5.x en una carpeta propia y/o que la vuelta a 2.7 borre en lugar de mover.
- Un umbral de espacio libre seguro y una lista verificada de rutas a borrar en MX5.
- Probar HR Rescue y `reboot loader` en hardware.
