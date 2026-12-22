# Respaldo del motor Evil 1.0.2

Programa de Windows (un solo .exe, sin instalar) que copia a la PC el motor Evil 2.7, el sistema y los datos
de la pedalera **antes** de instalar la 5.2. No modifica nada en la pedalera: solo crea una carpeta temporal
`.mx5bk_tmp` junto a los datos y la borra al terminar.

## Uso
1. Pedalera encendida, por USB, con **USB Audio apagado**, con el firmware que incluye el Bridge (0.6 o superior).
   Cerrá MX-Edit u otro programa que use su puerto MIDI (Windows solo deja abrirlo a uno).
2. Ejecutar `RespaldoEvil_1.0.2.exe`. Se abre una ventana negra (no la cierres: es el programa) y la página del
   programa en el navegador. Si no se abre sola, copiá la dirección que aparece en la ventana negra.
3. **Conectar** (elige solo los puertos "HeadRush..."; si no, elegilos a mano). Luego revisa la pedalera.
4. Marcá qué respaldar (motor, sistema completo, datos) y **Respaldar**. Cada archivo se baja y se compara por
   SHA-256 con la copia de la pedalera. Se puede cancelar.
5. Al final queda una carpeta con los archivos, `MANIFEST.json`, `SHA256SUMS.txt`, `info_dispositivo.txt` y `LEEME.txt`.
   "Verificar un respaldo ya hecho" repite la comprobación en la PC, sin la pedalera.

## Qué se guarda
- Motor: `/usr/Evil` completo y los servicios `evil*`/`mx5*` (`motor_evil_usr_Evil.tar.gz`).
- Sistema: partición raíz, particiones pequeñas sin montar (arranque/kernel) y los primeros 8 MiB del disco.
- Datos: `evil.db` (copia consistente con la shell sqlite del Bridge) y el resto de la carpeta de datos de Evil
  (sin el disco USB de la pedalera: ni `usb.img` ni `usb_mnt`; ese contenido se copia aparte por modo disco).
- No se guarda ningún número de serie (se quitan de la línea de arranque del kernel).
- Los datos pueden incluir licencias o activaciones de la cuenta: no los publiques.

## Volver a la 2.7
Este programa solo respalda. Para volver: reinstalar el Update.img 2.7 original (actualizador o modo recuperación)
y luego devolver los datos. Los `.img.gz` y el motor sirven para rearmar un Update.img idéntico si hace falta.

## Qué está probado y qué no
- Probado: toda la lógica (revisión, scripts de la pedalera, bajada por páginas, hashes, verificación, cancelación,
  reintento si se pierde una respuesta) contra un Bridge simulado que ejecuta los scripts de verdad sobre un
  árbol de archivos falso, con comparación byte a byte de las particiones.
- **No probado en hardware**: el acceso MIDI de Windows (winmm) ni la pedalera real. Si el primer "Conectar" falla,
  mandá el archivo `respaldo_evil_log.txt` que queda junto al .exe.
- Supuestos sin confirmar en tu pedalera: carpeta de datos `/media/az01-internal/Evil`, shell sqlite
  `/usr/Evil/Scripts/mx5bridge-sqlite3`, y que las herramientas gzip/tar/dd/base64/sha256sum existan. "Revisar"
  los comprueba antes de copiar nada (es solo lectura).
- El sistema completo es lo más lento (cientos de MB por SysEx, del orden de 100–200 KB/s). El programa muestra
  tamaño y tiempo estimado; si la pedalera no tiene espacio libre para el archivo temporal, omite ese elemento
  y lo avisa.
- Windows puede mostrar el aviso de SmartScreen ("editor desconocido") por ser un .exe sin firmar.

La parte del protocolo del Bridge sigue `docs/PROTOCOL.md` de MX-Edit (MIT, TicT4x).

## Cambios de la 1.0.2
- Corregido el error `respuesta ilegible del Bridge: json: cannot unmarshal number into Go struct field shellReply.ok of type bool`:
  el Bridge real manda `ok` como número (0/1) y el programa esperaba `true/false`. Ahora acepta ambos.
  Verificado solo con el Bridge simulado (que ahora también manda número); falta tu prueba con el Bridge real.

## Cambios de la 1.0.1
- El respaldo de datos ya no incluye `usb.img` (la imagen de 2,9 GB del disco USB de la pedalera), que en la 1.0.0
  se habría arrastrado por error. Si ya hiciste un respaldo con la 1.0.0, repetilo antes de usar `--con-datos` en el
  armador de "volver a 2.7" (el armador lo detecta y se niega).
