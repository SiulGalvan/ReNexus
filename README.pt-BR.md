<p align="center">
  <img src="assets/LockScreenLogo.png" alt="Project Renexus" width="740">
</p>

# Renexus 1.0.0 — Gerador de pacotes personalizados para dispositivos HeadRush anteriores

[English](README.md) | **Português** | [Español](README.es.md)

**Renexus 1.0.0** gera um pacote de atualização personalizado para **dispositivos HeadRush de gerações anteriores**, utilizando o rootfs do **Flex Prime 5.2.0**, o contêiner **MX5 2.7** e o **NexusCore** (versão fixada em `nexuscore.lock`).

> **Aviso:** Projeto não oficial. Firmware modificado pode inutilizar o equipamento. Leia `docs/ESTADO.md` e `docs/VOLVER_A_2.7.md`, faça backup e conheça as opções de recuperação do seu modelo antes de instalar. Nenhum firmware proprietário é distribuído.

## Saída gerada

A saída inclui `FirmwareUpdater/` com `Update.img`, `Config.json` e `Background.png`, além de `construccion.json` (operações e hashes). Se for fornecido o atualizador MX5 para Windows (`.exe`/`.zip`), também poderá incluir `FirmwareUpdater.exe` e `libusb-1.0.dll`; esses arquivos podem faltar se apenas um `Update.img` avulso for fornecido.

```text
FirmwareUpdater/
  FirmwareUpdater.exe    (quando fornecido o atualizador oficial MX5 do Windows)
  libusb-1.0.dll         (quando fornecido o atualizador oficial MX5 do Windows)
  Update.img
  Config.json
  Background.png
construccion.json
```

## Arquivos necessários

- Atualizador ou imagem do **Flex Prime 5.2.0**.
- Atualizador ou imagem da **MX5 2.7** (preferencialmente `.exe`/`.zip` do Windows).
- Binário **sqlite3 ARM estático** fornecido pelo usuário para o módulo `diag`.

Obtenha os atualizadores oficiais ou selecione-os no menu. A interface gráfica pode baixá-los automaticamente.

## Estrutura do repositório

| Caminho | Função |
|---|---|
| `renexus/` | CLI: `python -m renexus` |
| `renexus_menu/`, `run_renexus_menu.py`, `build_menu_exe.bat` | Interface gráfica e compilador do EXE |
| `modules/` | Módulos de modificação da imagem |
| `assets/` | `Config.json`, `Background.png` |
| `docs/` | Estado, módulos e retorno à 2.7 |
| `tools/` | HR Rescue, diagnóstico NCM e ferramentas de backup |
| `nexuscore.lock` | Versão/API necessária do NexusCore |

## Requisitos

- **Windows 10/11** (ambiente testado).
- **Python 3.10+**
- **tkinter** para a interface gráfica.
- NexusCore instalado, em `../nexuscore` ou localizado por `NEXUSCORE_PATH`.
- A compressão pode levar vários minutos e utilizar cerca de **1 GB de RAM livre**.

## Opção A: menu gráfico (recomendada)

Abra `Renexus_Menu.exe`. Selecione os arquivos Flex/MX5 (`.zip`, `.exe`, `Update.img`) ou ative o download automático. Use o `sqlite3` ARM incluído. Ajuste os módulos (todos selecionados por padrão), forneça opcionalmente uma **chave pública SSH** `.pub` para desenvolvimento, escolha a pasta de saída, execute **Verificar módulos** e depois **Gerar pacote (FirmwareUpdater)**.

O menu extrai os ZIPs oficiais e detecta seu conteúdo. Se faltar `sqlite3` com `diag` selecionado, a construção falhará ou solicitará o arquivo. Se `ssh-key` for selecionado sem `.pub`, a construção poderá continuar sem o parâmetro SSH e exibir um aviso.

## Opção B: compilar o EXE do menu

Na raiz do repositório Renexus, instale Python 3.10+ com **tcl/tk and IDLE** e **Add python.exe to PATH**. Recomenda-se NexusCore em `../nexuscore` e `sqlite3` ARM em `assets/sqlite3` (preferido) ou `tools/sqlite3`. Execute `build_menu_exe.bat`; o resultado será `dist\Renexus_Menu.exe`.

O BAT procura `py -3.12`, `py -3` ou `python`, verifica tkinter, cria `.venv`, instala PyInstaller, inclui NexusCore e sqlite3 quando disponíveis e empacota a GUI com `--onefile --windowed`. Se falhar, a janela permanece aberta; verifique PATH, tkinter, diretório de trabalho, NexusCore e dependências.

## Opção C: linha de comando

```powershell
python -m renexus check
python -m renexus build --flex "RUTA/Flex.zip" --mx5 "RUTA/MX5.zip" --out salida --sqlite3 "RUTA/sqlite3"
python -m renexus build --flex "RUTA/Flex.zip" --mx5 "RUTA/MX5.zip" --out salida --sqlite3 "RUTA/sqlite3" --ssh-pubkey "RUTA/id_ed25519.pub"
```

`--sqlite3` é obrigatório na CLI atual para `diag`. `--ssh-pubkey` é opcional e deve apontar exclusivamente para uma **chave pública**. A construção verifica a compatibilidade com `nexuscore.lock`.

## Módulos incluídos

### NexusDIAG: ferramenta de diagnóstico

Ferramenta de diagnóstico e monitoramento de hardware que fornece informações detalhadas sobre o estado operacional do dispositivo.

**Parâmetros monitorados:**

* Utilização dos núcleos da CPU.
* Estado da RAM: memória livre, usada e em cache.
* Temperatura de operação.
* Detecção de limitação térmica de desempenho.
* Detecção de estouro de memória.

### NexusNET: conexão de rede por USB

Implementação de conectividade de rede USB por meio de um computador, permitindo conectar a pedaleira à rede sem uma interface Wi-Fi integrada.

### Modos de compatibilidade

O NexusNET aceita vários protocolos de conexão para garantir compatibilidade com diferentes sistemas operacionais:

|Protocolo|Compatibilidade prevista|
|:-|:-|
|**RNDIS**|Windows 10 e versões anteriores|
|**ECM**|macOS e Android (suporte a Android ainda não testado)|
|**NCM**|Windows 11|
|**Automode**|Detecção automática do protocolo|

**Automode:** alterna automaticamente entre RNDIS, ECM e NCM até receber uma resposta de ping. Isso aumenta o tempo de inicialização, sendo recomendado apenas para uso com vários sistemas operacionais.

**Seleção manual:** também é possível definir o protocolo editando o arquivo `nexusnet.mode`, localizado no diretório raiz do dispositivo.

### Modos de conectividade

O NexusNET possui dois modos de operação:

**A. Modo sem Internet**

Estabelece conexão local entre o computador e a pedaleira sem acesso à Internet. Use o IP `192.168.7.2`.

* Permite acesso ao editor web.

**B. Modo com Internet**

Permite compartilhar a Internet do computador com a pedaleira por meio do Compartilhamento de Conexão com a Internet (ICS) do Windows. Use o IP `192.168.137.2`.

* Requer ICS ativado no computador host.
* Fornece acesso a serviços online e recursos que dependem da Internet.

Os recursos disponíveis nesse modo incluem:

* Integração com Dropbox.
* Acesso ao Tidal.
* Ativação de pacotes de bateria.
* Acesso ao HR Cloud.
* Acesso ao TONE3K.

Esses recursos podem ser acessados pelo editor web ou diretamente na pedaleira, desde que ela permaneça conectada a um computador com Internet.
### `evil-gates`

Patches binários em `/usr/Evil/Evil`, verificados pelo SHA256 original e offsets de `patches.json`: `isConnected`, `isWindows`, acesso ao menu DEV e invalidação de três unidades QV4. Não inclui o binário Evil; o mapeamento exato dos bytes QV4 para patches QML não está definido.

### `dns-no-dnssec`

Substitui `/etc/systemd/resolved.conf` por `DNSSEC=no` e `DNSOverTLS=no` para evitar algumas falhas de DNS, como no compartilhamento de Internet do Windows.

### `ssh-key`

Adiciona uma chave pública OpenSSH a `/root/.ssh/authorized_keys` usando `ssh_pubkey`. Verifica o formato básico e rejeita chaves privadas. Nunca compartilhe sua chave privada.

## HR Rescue

**HR Rescue**, em `tools/hr-rescue`, é uma ferramenta GUI/CLI separada para gerar e validar um `Update.img` de resgate a partir do firmware oficial 2.7 ou de uma imagem fornecida pelo usuário.

- **Volver v3 (`--wipe`)**: apaga a partição de dados no primeiro boot (presets, banco de dados, `usb.img` e resíduos de 5.x); pode restaurar um `evil.db` fornecido e mantém o banco de fábrica se a restauração falhar. **A exclusão é irreversível.**
- **Rede USB de diagnóstico**: RNDIS (Windows 10), NCM (Windows 11), ECM (macOS); dispositivo `192.168.7.1/24`; console root sem senha na porta `2323`, apenas por USB. No modo de resgate ativo, é esperado que o mecanismo Evil permaneça no logotipo durante a investigação do dispositivo, sem loop de inicialização.
- **Validação**: verifica estrutura FIT, hashes, ext4, scripts e arquivos essenciais; gera `VALIDACION.txt`.
- **Console**: comandos sugeridos/interativos e reinicialização no modo de atualização.

```powershell
python -m hrrescue
python -m hrrescue build --model pedalboard --wipe --yes --db evil.db --net ncm
python -m hrrescue build --src MiUpdate.img --net rndis
python -m hrrescue validate Update.img
python -m hrrescue console --suggested
python -m hrrescue console --reboot-loader
```

`tools/hr-rescue/build_exe.bat` → `dist/HR_Rescue.exe`.

**Atenção:** nem todas as funções foram testadas em todos os modelos; Gigboard não possui recuperação pelos pedais. Antes de usar o console, configure a interface USB do PC com IP fixo `192.168.7.2/24`.

## Procedimento recomendado

1. Leia `docs/ESTADO.md` e `docs/VOLVER_A_2.7.md`.
2. Prepare uma versão do NexusCore compatível com `nexuscore.lock`.
3. Obtenha os atualizadores oficiais Flex 5.2.0 e MX5 2.7 e o `sqlite3` ARM correto.
4. Gere o pacote pelo menu ou CLI e confira `construccion.json`.
5. Use `FirmwareUpdater.exe` com a MX5 no modo de atualização.

## Solução de problemas

| Problema | Verificação |
|---|---|
| NexusCore não encontrado | Use `../nexuscore` ou `NEXUSCORE_PATH`. |
| Incompatibilidade com `nexuscore.lock` | Instale a versão necessária. |
| tkinter ausente | Reinstale Python com **tcl/tk and IDLE**. |
| Falha em `diag` | Verifique o binário ARM e o SHA1. |
| Falta `FirmwareUpdater.exe` | Forneça o atualizador MX5 `.exe`/`.zip` do Windows. |
| Build lento ou alto uso de RAM | A compressão xz pode levar minutos e usar ~1 GB. |

## Estado e limitações

**Aviso:** Projeto não oficial. Firmware modificado pode inutilizar o equipamento. Leia `docs/ESTADO.md` e `docs/VOLVER_A_2.7.md`, faça backup e conheça as opções de recuperação do seu modelo antes de instalar. Nenhum firmware proprietário é distribuído.

## Troubleshooting
Alguns problemas gerais durante os testes causados pelo OS já foram relatados e corrigidos com sucesso, se você tiver problemas relacionados ao uso do nexusnet, verifique o `docs/Common Fixes.md`

## Aviso legal e de segurança

**Aviso:** Projeto não oficial. Firmware modificado pode inutilizar o equipamento. Leia `docs/ESTADO.md` e `docs/VOLVER_A_2.7.md`, faça backup e conheça as opções de recuperação do seu modelo antes de instalar. Nenhum firmware proprietário é distribuído.

## Créditos
Obrigado a todas as pessoas que testaram a MX5 e, durante um mês e meio, ajudaram a verificar a estabilidade e o funcionamento do núcleo e seus módulos.
Agradecemos também o trabalho dos seguintes repositórios que inspiraram o desenvolvimento deste projeto:

Tertimun, por fornecer os kernels e a documentação para começar a adaptação para Gigboard e Pedalboard:
[tertiumndatur/linux-kernel-rk3288](https://github.com/tertiumndatur/linux-kernel-rk3288)

TicT4x, por desenvolver o Bridge, que permitiu reunir os dados necessários sobre o hardware da MX5 antes do início do desenvolvimento:
[TicT4x/MX-Edit](https://github.com/TicT4x/MX-Edit)
