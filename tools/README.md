# Herramientas de la vuelta a 2.7

Guía completa: `../docs/VOLVER_A_2.7.md` (lee primero qué está probado y qué no).

| Carpeta | Para qué sirve | Estado |
|---|---|---|
| `hr-rescue/` | **HR Rescue 0.2.0**: genera un `Update.img` de rescate (borrado de datos + restauración de `evil.db`, y/o red USB de diagnóstico) y valida el resultado. GUI y línea de comandos. | Recuperación de un equipo que no arranca verificada en hardware real (MX5, Pedalboard y Gigboard). Los paquetes *0.3.0* (Gigboard, con vigilante) y MX5 B 0.9.0 (vigilante con `reboot loader`) se entregaron aparte; **su código del vigilante no está en esta fuente 0.2.0**. |
| `respaldo-evil/` | **RespaldoEvil 1.0.1** (Go, solo Windows): copia motor, sistema y datos de un 2.7 con Bridge antes de instalar la 5.x. Solo fuente: no hay binario en el repositorio; hay que compilarlo con Go para Windows. | Solo contra un Bridge simulado. |
| `diagnostico-ncm/` | Arma un paquete 2.7 de diagnóstico: red USB NCM y consola de root en `192.168.7.1:2323`, sin arrancar Evil. `diag_shell.py` es la consola mínima. | Funcionó en una Pedalboard con Windows 11. |
| `obsoleto/volver-2.7-v2/` | Armador antiguo de "volver a 2.7" que **mueve** los datos en vez de borrarlos. | **No usar.** Causó el logo fijo en la Pedalboard. Se conserva solo como historial. |

Ninguna carpeta contiene firmware ni binarios: las herramientas toman tus propios archivos oficiales (o los de otro firmware 2.7 tuyo).
Código de terceros (MIT, TicT4x/mxedit): `hr-rescue/hrrescue/vendor/` y los `fitpatch.py` sueltos; ver `../THIRD_PARTY_LICENSES.md`.
