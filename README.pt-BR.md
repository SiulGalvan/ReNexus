# Renexus 1.0.2 — Gerador de pacotes personalizados para dispositivos HeadRush
*Instale o firmware 5.2 nos seus dispositivos HeadRush legados.*

<p align="center"><img src="assets/LockScreenLogo.png" alt="Project Renexus" width="740"></p>

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-orange.svg)](LICENSE)
[![Models ready: MX5](https://img.shields.io/badge/MODELS%20READY-MX5-green)](#)
[![Models beta: Pedalboard and Gigboard](https://img.shields.io/badge/MODELS%20ON%20BETA-Pedalboard%20%26%20Gigboard-red)](#)
[![Release: v1.0.3](https://img.shields.io/badge/Version-1.0.3%20DocMAC%20Update-blue)](#)

[English](README.md) | **Português** | [Español](README.es.md)

**Renexus 1.0.2** gera um pacote de atualização personalizado para **dispositivos HeadRush de gerações anteriores**, utilizando o rootfs do **Flex Prime 5.2.0**, o contêiner da **MX5 2.7** e o **NexusCore** (versão fixada em `nexuscore.lock`).

> **[☕ Doações](https://buymeacoffee.com/johnstarcz).** ReNexus continuará sendo um projeto aberto, em constante evolução, com novas funções por meio do sistema de módulos. Se quiser ajudar a expandi-lo, considere fazer uma doação para apoiar o desenvolvimento.

> **Aviso.** Firmware não oficial, sem afiliação com HeadRush/inMusic. A instalação é por sua conta e risco e pode anular a garantia. Para voltar ao original, instale um atualizador 2.7 gerado pelo HR Recovery.

---

### Como baixar o projeto (Releases)

Para instalar a modificação, baixe o ReNexus Menu e utilize-o para gerar o pacote de atualização.

| Arquivo | Descrição | Download direto |
|---|---|---|
| **ReNexus Menu** | Versão para Windows | Não informado |
| **ReNexus Menu** | Versão para macOS | Não informado |
| **HR Rescue** | Ferramenta para restaurar o estado de fábrica após uma falha ou retornar à versão 2.7 | [Baixar](https://github.com/SiulGalvan/Headrush-Forge-Patcher/releases/download/v1.0/MX_FORGE_PATCHER_V1.exe) |

## Instalação

1. Baixe o ReNexus Menu para Windows ou Mac.
2. Execute o ReNexus Menu e selecione **Gerar pacote**.
3. Aguarde a geração, normalmente de 4 a 5 minutos, dependendo do computador.
4. Selecione **Abrir pasta de saída**.
5. Execute `FirmwareUpdater` (deve mostrar um fundo com o nome do projeto).
6. Conecte o dispositivo HeadRush no modo de atualização de firmware.
7. Instale a atualização.
8. Pronto! A primeira inicialização pode levar até 3 minutos para criar os novos arquivos do sistema.

A saída inclui `FirmwareUpdater/` com `Update.img`, `Config.json` e `Background.png`, além de `construccion.json` (operações e hashes).

## Isenção de responsabilidade

Ao utilizar esta modificação, você assume integralmente os riscos. O desenvolvedor não se responsabiliza por possíveis danos, inclusive permanentes, decorrentes da instalação ou utilização.

## Estrutura do repositório

| Caminho | Função |
|---|---|
| `renexus/` | CLI: `python -m renexus` |
| `renexus_menu/`, `run_renexus_menu.py`, `build_menu_exe.bat` | Interface gráfica e compilação do EXE |
| `modules/` | Módulos que modificam a imagem |
| `assets/` | `Config.json`, `Background.png` |
| `docs/` | Estado, módulos e retorno à versão 2.7 |
| `tools/` | HR Rescue, diagnóstico NCM e ferramentas de backup |
| `nexuscore.lock` | Versão/API exigida do NexusCore |

## Funções / Módulos para uso comum

### NexusDIAG: ferramenta de diagnóstico

Monitoramento e diagnóstico do estado operacional do hardware:

- Utilização dos núcleos da CPU.
- RAM livre, usada e em cache.
- Temperatura de funcionamento.
- Detecção de limitação térmica de desempenho.
- Detecção de estouro de memória.

### NexusNET: rede por USB

Permite conexão de rede por meio de um computador via USB, sem necessidade de Wi-Fi integrado.

### Modos de compatibilidade

| Protocolo | Compatibilidade prevista |
|---|---|
| **RNDIS** | Windows 10 e anteriores |
| **ECM** | macOS e Android (Android ainda não testado) |
| **NCM** | Windows 11 |
| **Automode** | Detecção automática do protocolo |

**Automode:** alterna entre RNDIS, ECM e NCM até obter resposta a um ping. Isso aumenta o tempo de inicialização, portanto é recomendado principalmente para uso com vários sistemas operacionais.

**Seleção manual:** edite `mx5net.mode` no diretório raiz do dispositivo.

### Modos de conectividade

**Offline:** conexão local entre computador e pedaleira sem Internet, usando o IP `192.168.7.2`. Permite acesso ao editor web.

**Online:** compartilha a Internet do computador via Compartilhamento de Conexão com a Internet (ICS) do Windows, usando o IP `192.168.137.2`. O ICS precisa estar ativado no computador. Oferece Dropbox, Tidal, ativação de pacotes de bateria, HR Cloud e TONE3K, pelo editor web ou diretamente na pedaleira enquanto conectada a um computador com Internet.

### `evil-gates`

Patches binários em `/usr/Evil/Evil`, verificados pelo SHA256 original e offsets em `patches.json`: `isConnected` e `isWindows`.

### `dns-no-dnssec`

Substitui `/etc/systemd/resolved.conf` com `DNSSEC=no` e `DNSOverTLS=no` para evitar certas falhas de DNS, como ao compartilhar Internet pelo Windows.

## Módulos avançados para desenvolvimento

### `ssh-key`

Adiciona uma chave pública OpenSSH a `/root/.ssh/authorized_keys` por meio de `ssh_pubkey`. Verifica o formato básico e rejeita chaves privadas. Nunca compartilhe sua chave privada.

### `timesync` (beta)

Ajuda o `systemd-timesyncd` a obter a hora correta quando há rota de rede (servidores NTP alternativos e tentativas automáticas). Depois da validação, interrompe o serviço de horário pelo restante da sessão. Não altera o relógio na inicialização nem salva a hora. Útil quando o login no HR Cloud fica carregando por causa do horário incorreto. Detalhes: `docs/README_timesync.md`.

## HR Rescue

Ferramenta independente GUI/CLI para gerar e validar uma imagem de resgate `Update.img` a partir do firmware oficial 2.7 ou de uma imagem fornecida pelo usuário.

- **Volver v3 (`--wipe`)** apaga a partição de dados na primeira inicialização (presets, banco de dados, `usb.img` e resíduos 5.x). Pode restaurar um `evil.db` fornecido e mantém o banco de fábrica se a restauração falhar. **A exclusão é irreversível.**
- **Rede USB de diagnóstico:** RNDIS (Windows 10), NCM (Windows 11), ECM (macOS), dispositivo `192.168.7.1/24`, console root sem senha na porta `2323`, somente por USB. No modo de resgate ativo, o Evil permanecer no logotipo é esperado durante o diagnóstico, sem loop de inicialização.
- **Validação:** verifica estrutura FIT, hashes, ext4, scripts e arquivos essenciais; gera `VALIDACION.txt`.
- **Console:** comandos sugeridos ou interativos e reinicialização no modo de atualização.

## Solução de problemas

| Problema / pergunta | Verificação / resposta |
|---|---|
| FirmwareUpdater para em 70% | Associado a um ciclo de verificação. Feche o FirmwareUpdater pelo Gerenciador de Tarefas sem desconectar a pedaleira e reinicie o processo de instalação. |
| Posso carregar meus rigs da versão 2.7? | Não. Os dados 2.7 usam um formato diferente do 5.2; podem ser lidos, mas causam vários erros no sistema. |
| A primeira inicialização demora | Normal: o dispositivo precisa criar os dados do novo firmware. |
| Inicialização ou desligamento lento | Associado ao NexusDIAG salvando um log longo da sessão anterior. Instale ReNexus sem o módulo DIAG para evitar isso. |
| Posso instalar no Gigboard ou Pedalboard? | No momento, somente a MX5 está disponível. Gigboard e Pedalboard ainda estão em testes e desenvolvimento. |
| Problemas com ICS | Cada computador possui configurações diferentes; não é possível garantir ICS em todos. Entre em contato com o projeto para ajuda no diagnóstico do acesso web. |

## Relato de problemas

Alguns problemas relacionados ao sistema operacional foram relatados e corrigidos durante os testes. Para problemas com NexusNET, consulte `docs/Common Fixes.md`.

## Créditos

Obrigado a todas as pessoas que testaram a MX5 durante um mês e meio e ajudaram a verificar a estabilidade e o funcionamento do núcleo e seus módulos.

Agradecimentos também aos projetos que inspiraram este trabalho:

- **Tertimun**, pelos kernels e documentação para iniciar a adaptação a Gigboard e Pedalboard: [linux-kernel-rk3288](https://github.com/tertiumndatur/linux-kernel-rk3288).
- **TicT4x**, pelo Bridge, que permitiu coletar informações do hardware MX5 antes do desenvolvimento: [MX-Edit](https://github.com/TicT4x/MX-Edit).
