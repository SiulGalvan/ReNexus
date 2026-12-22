# Estado y alcance (0.1.0)

## Probado
- **MX5 B 0.8.1** (la imagen que este repositorio reproduce) se instaló y se ha usado en la MX5 del autor.
- La reconstrucción desde cero con NexusCore + estos módulos coincide con esa imagen en las 7.954 entradas del sistema de archivos
  (tipo, permisos, dueño, tamaño y contenido). Excepción: 2 bytes de relleno del dtb, sin significado. `e2fsck` limpio, FIT verificado.

## No probado
- La imagen reconstruida **no se ha instalado** en ninguna MX5 (solo comparada con la 0.8.1 entregada). No es idéntica byte a byte: cambian la fecha de la cabecera FIT y la compresión.
- La base sola de NexusCore (sin módulos) no se ha instalado nunca.
- Volver al 2.7 desde esta imagen (ver `VOLVER_A_2.7.md`, con el estado de cada ruta y herramienta).
- Otros modelos (Pedalboard MG01, Gigboard HG02) y otros ordenadores distintos a Windows 10/11 y macOS 15.7 para la red USB (RNDIS: Windows 10, NCM: Windows 11, ECM: macOS).

## Conocido
- `evil-gates` va en un solo módulo porque no se sabe qué byte de invalidación QV4 acompaña a cada parche QML.
- La imagen conserva `az01-update`, `az01config`, `touch-fw-update`, `az01-reset-bootcount` y `production-test-app` de la Flex activos; no se han neutralizado.
  Un análisis ajeno de documentación sugiere que `az01config` podría escribir en la partición de U-Boot; no está verificado aquí.
