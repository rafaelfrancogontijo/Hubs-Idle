# Hubs Idle

Painel (Hub) e bot que controlam contas do jogo **Huntera** (huntera.com.br) numa janela só: caçada, treino na cidade, bosses, modo bestiário, imbuements, loot e partys.
O painel é em C# (WinForms + WebView2) e o bot em Python (só biblioteca padrão), falando com o jogo pelo protocolo de depuração do navegador (porta local 127.0.0.1).

## O que precisa ter instalado (e baixar se faltar)
| O quê | Para quê | Onde |
|---|---|---|
| Windows 10 ou 11 (64 bits) | rodar | |
| .NET Framework 4 | compilar o painel | já vem com o Windows |
| **Python 3.13** | o bot | https://www.python.org/downloads/ (marque "Add python.exe to PATH") |
| **WebView2 Runtime** | mostrar o jogo dentro do painel | já vem no Windows 11; senão https://developer.microsoft.com/microsoft-edge/webview2/ (Evergreen Standalone) |

As DLLs do WebView2 já estão em `app_novo`. O bot não usa IA: não há modelo para baixar.

## Instalar (rápido)
1. Baixe o repositório (botão verde **Code > Download ZIP**) e extraia em qualquer pasta.
2. Dê dois cliques em **`Instalar.bat`**. Uma janela pergunta **onde instalar** (escolha a pasta), o instalador copia tudo, compila o `HunteraHub.exe` e cria o atalho **Hubs Idle** (com o ícone) na Área de Trabalho. Ele avisa se faltar Python ou WebView2 e diz onde baixar.
3. Abra o **Hubs Idle**, entre nas suas contas dentro dele e use a barra lateral (Party > Ligar bot). Em cada conta do Huntera você escolhe a função do personagem (EK, RP, ED ou MS); pode usar só as que tiver.

Se o Windows bloquear o script, rode no PowerShell: `powershell -ExecutionPolicy Bypass -File Instalar.ps1`.

O programa não guarda senhas: você entra no jogo normalmente dentro da janela dele.

## Avisos
- Veja `config.json` antes de usar: limites, itens a vender e caçadas são do dono original e precisam ser ajustados ao seu personagem.
- O bot não burla CAPTCHA nem anti-bot, a porta de controle fica só em 127.0.0.1, e ele não faz compras com dinheiro real.
- Use por sua conta e risco e confira as regras do jogo sobre automação.
