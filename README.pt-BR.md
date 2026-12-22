<p align="center">
  <img src="assets/LockScreenLogo.png" alt="Project Renexus" width="740">
</p>

# Renexus 0.3.0 — Ferramentas para criar firmware personalizado para HeadRush MX5

[English](README.md) | **Português** | [Español](README.es.md)

**Renexus 0.3.0** cria um pacote de atualização personalizado para **HeadRush MX5 (HG04)** usando o rootfs do **Flex Prime 5.2.0 (HG12)**, o contêiner da **MX5 2.7** e o **NexusCore** (versão fixada em `nexuscore.lock`). Esta versão reproduz a base **MX5 B 0.8.1** por meio de módulos.

> **Aviso:** Projeto não oficial. Firmware modificado pode inutilizar o equipamento. Leia `docs/ESTADO.md` e `docs/VOLVER_A_2.7.md`, faça backups e conheça as opções de recuperação do seu modelo antes de instalar. Firmware proprietário não é distribuído.

## O que é gerado

A saída inclui `FirmwareUpdater/` com `Update.img`, `Config.json` e `Background.png`, além de `construccion.json` (operações e hashes). Se a entrada MX5 for um atualizador Windows `.exe`/`.zip`, também pode incluir `FirmwareUpdater.exe` e `libusb-1.0.dll`; esses arquivos podem faltar quando apenas um `Update.img` avulso é fornecido.

```text
FirmwareUpdater/
  FirmwareUpdater.exe    (when supplied by the official Windows MX5 updater)
  libusb-1.0.dll         (when supplied by the official Windows MX5 updater)
  Update.img
  Config.json
  Background.png
construccion.json
```

## Arquivos necessários

- Atualizador ou imagem do **Flex Prime 5.2.0**.
- Atualizador ou imagem da **MX5 2.7** (`.exe`/`.zip` Windows recomendado).
- Binário **sqlite3 ARM estático** fornecido pelo usuário para o módulo `diag`.

Obtenha os atualizadores oficiais ou selecione-os no menu. A GUI pode baixá-los automaticamente.

- [Flex Prime 5.2.0 (Windows)](https://cdn.inmusicbrands.com/Software/SGEE/52/HeadRush%20Flex%20Prime%205.2.0%20Firmware%20Updater%20-%20Win.exe.zip)
- [MX5 2.7 (Windows)](https://cdn.inmusicbrands.com/HeadRush/FW/Aug24_Firmware_Updates/MX5%20v2.7/Windows%20Updater/HeadRush%20MX5%202.7%20Firmware%20Updater%20-%20Win.exe.zip)

## Estrutura do repositório

| Path | Role |
|---|---|
| `renexus/` | CLI: `python -m renexus` |
| `renexus_menu/`, `run_renexus_menu.py`, `build_menu_exe.bat` | GUI and EXE builder |
| `modules/` | Image modification modules |
| `assets/` | `Config.json`, `Background.png` |
| `docs/` | Status, modules, return to 2.7 |
| `tools/` | HR Rescue, NCM diagnostics, backup utilities |
| `nexuscore.lock` | Required NexusCore version/API |

## Requisitos

- **Windows 10/11** (ambiente testado).
- **Python 3.10+**, recomendado 3.12 (3.12/3.13 testados).
- **tkinter** para a GUI.
- NexusCore instalado, em `../nexuscore`, ou localizado por `NEXUSCORE_PATH`.
- A compressão pode levar vários minutos e usar cerca de **1 GB de RAM livre**.

## Opção A: menu gráfico (recomendada)

Abra `Renexus_Menu.exe`. Selecione os arquivos Flex/MX5 (`.zip`, `.exe`, `Update.img`) ou habilite o download automático. Use o `sqlite3` ARM integrado, se disponível, ou selecione-o manualmente. Ajuste os módulos (todos selecionados por padrão para reproduzir 0.8.1), forneça opcionalmente uma **chave pública SSH** `.pub`, escolha a pasta de saída, execute **Verificar módulos (check)** e depois **Gerar pacote (FirmwareUpdater)**. Com a MX5 no modo de atualização, abra `FirmwareUpdater.exe` se estiver incluído.

O menu extrai ZIPs oficiais e detecta seus arquivos. Se faltar `sqlite3` com `diag` selecionado, a construção falha ou solicita o arquivo. Selecionar `ssh-key` sem `.pub` pode permitir continuar sem o parâmetro SSH e exibir um aviso.

## Opção B: compilar o EXE do menu

Na raiz do repositório Renexus, instale Python 3.10+ com **tcl/tk and IDLE** e **Add python.exe to PATH**. Recomenda-se NexusCore em `../nexuscore` e `sqlite3` ARM em `assets/sqlite3` (preferido) ou `tools/sqlite3`. Execute `build_menu_exe.bat`; o resultado é `dist\Renexus_Menu.exe`.

O BAT procura `py -3.12`, `py -3` ou `python`; verifica tkinter, cria `.venv`, instala PyInstaller, inclui NexusCore e sqlite3 quando disponíveis e empacota a GUI com `--onefile --windowed`. Se falhar, a janela permanece aberta; verifique PATH, tkinter, diretório, NexusCore e dependências.

## Opção C: linha de comando

```powershell
python -m renexus check
python -m renexus build --flex "RUTA/Flex.zip" --mx5 "RUTA/MX5.zip" --out salida --sqlite3 "RUTA/sqlite3"
python -m renexus build --flex "RUTA/Flex.zip" --mx5 "RUTA/MX5.zip" --out salida --sqlite3 "RUTA/sqlite3" --ssh-pubkey "RUTA/id_ed25519.pub"
```

`--sqlite3` é obrigatório na CLI atual para `diag`. `--ssh-pubkey` é opcional e deve apontar apenas para uma **chave pública**. A construção verifica compatibilidade com `nexuscore.lock`.

## Módulos incluídos

### `nexusnet`

Rede USB: RNDIS/ECM/NCM/auto, IPs `192.168.7.1` e `192.168.137.2`, DHCP opcional e logs persistentes. Instala `mx5net-usb.sh`, `mx5net-dhcp.script`, `mx5net.service`, `90-mx5-usbnet.conf` e integra scripts USB do Evil (`usb-otg-audio-start.sh`, `usb-otg-audio-stop.sh`, `setup-mass-storage.sh`, `remove-mass-storage.sh`).

### `diag`

Diagnóstico somente leitura e backup de `evil.db` no boot. Instala `sqlite3` ARM em `/usr/bin/sqlite3`, verifica SHA1 `de835699d712c564a69c135e7cbeefa132c5db2d`, adiciona `mx5-backup-evildb`, `mx5-diag-dump`, `mx5-diag-ext`, `mx5-diag-log` e serviços systemd.

### `evil-gates`

Patches binários em `/usr/Evil/Evil` verificados por SHA256 original e offsets em `patches.json`: `isConnected`, `isWindows`, acesso ao menu DEV e invalidação de três unidades QV4. Não inclui o binário Evil; o mapeamento exato dos bytes QV4 para patches QML não está estabelecido.

### `dns-no-dnssec`

Substitui `/etc/systemd/resolved.conf` por `DNSSEC=no` e `DNSOverTLS=no` para evitar certos problemas de DNS, como ao compartilhar Internet pelo Windows.

### `ssh-key`

Adiciona chave pública OpenSSH a `/root/.ssh/authorized_keys` usando `ssh_pubkey`. Valida o formato básico e rejeita chaves privadas. Nunca compartilhe a chave privada.

## HR Rescue

**HR Rescue**, em `tools/hr-rescue`, é uma ferramenta GUI/CLI separada para gerar e validar um `Update.img` de resgate a partir do firmware oficial 2.7 ou de uma imagem fornecida pelo usuário.

- **Volver v3 (`--wipe`)**: apaga a partição de dados no primeiro boot (presets, banco de dados, `usb.img`, resíduos 5.x); pode restaurar um `evil.db` fornecido e mantém o banco de fábrica se a restauração falhar. **A exclusão é irreversível.**
- **Rede USB de diagnóstico**: RNDIS (Windows 10), NCM (Windows 11), ECM (macOS); dispositivo `192.168.7.1/24`; console root sem senha na porta `2323`, somente por USB. Não há SSH no 2.7. No resgate, Evil permanecer no logotipo é esperado.
- **Validação**: estrutura FIT, hashes, ext4, scripts e arquivos principais; gera `VALIDACION.txt`.
- **Console**: comandos sugeridos/interativos e reinicialização em modo de atualização.

```powershell
python -m hrrescue
python -m hrrescue build --model pedalboard --wipe --yes --db evil.db --net ncm
python -m hrrescue build --src MiUpdate.img --net rndis
python -m hrrescue validate Update.img
python -m hrrescue console --suggested
python -m hrrescue console --reboot-loader
```

`tools/hr-rescue/build_exe.bat` → `dist/HR_Rescue.exe`.

**Atenção:** nem todas as funções foram testadas em todos os modelos; Gigboard não possui recuperação por footswitches. Antes de usar o console, configure IP USB fixo `192.168.7.2/24` no PC.

## Fluxo recomendado

1. Leia `docs/ESTADO.md` e `docs/VOLVER_A_2.7.md`.
2. Prepare NexusCore compatível com `nexuscore.lock`.
3. Obtenha atualizadores oficiais Flex 5.2.0 e MX5 2.7 e o `sqlite3` ARM correto.
4. Gere o pacote pelo menu ou CLI e confira `construccion.json`.
5. Use `FirmwareUpdater.exe` com a MX5 em modo de atualização.

## Solução de problemas

| Problema | Verificação |
|---|---|
| NexusCore não encontrado | Use `../nexuscore` ou `NEXUSCORE_PATH`. |
| Incompatibilidade com `nexuscore.lock` | Instale a versão exigida. |
| tkinter ausente | Reinstale Python com **tcl/tk and IDLE**. |
| Falha em `diag` | Verifique binário ARM e SHA1. |
| Falta `FirmwareUpdater.exe` | Forneça o atualizador MX5 `.exe`/`.zip` Windows. |
| Build lento / muita RAM | Compressão xz pode levar minutos e usar ~1 GB. |

## Estado e limitações

**Aviso:** Projeto não oficial. Firmware modificado pode inutilizar o equipamento. Leia `docs/ESTADO.md` e `docs/VOLVER_A_2.7.md`, faça backups e conheça as opções de recuperação do seu modelo antes de instalar. Firmware proprietário não é distribuído.

## Créditos e licenças

Consulte as licenças do repositório e `THIRD_PARTY_LICENSES.md`. HR Rescue usa módulos do **HR.FORGE.PATCHER** de TicT4x (MIT), conforme seu README.

## Aviso legal e de segurança

**Aviso:** Projeto não oficial. Firmware modificado pode inutilizar o equipamento. Leia `docs/ESTADO.md` e `docs/VOLVER_A_2.7.md`, faça backups e conheça as opções de recuperação do seu modelo antes de instalar. Firmware proprietário não é distribuído.
