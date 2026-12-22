"""Monta a cópia PÚBLICA do bot a partir da privada (só quando o dono pedir).

Uso:  python publicar_publico.py            -> monta D:\\Jogos\\HunteraBot_publico e mostra o que mudou (não envia nada)
      python publicar_publico.py --enviar   -> também faz commit e push para o repositório público

Fica de fora: configurações e anotações pessoais (config, farm, favoritos, perfis, conjuntos, drops, mortes, erros, afazeres...),
e os nomes dos personagens/dono são trocados por nomes genéricos. Só entram código, o compilador do Hub e dados públicos do jogo.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).parent
DESTINO = Path(r"D:\Jogos\HunteraBot_publico")
REMOTO = "Hubs-Idle"

FORA = {  # arquivos pessoais (raiz)
    "favoritos.json", "perfis.json", "conjuntos.json", "bosses_config.json", "skills.json", "bolsas.json",
    "raridade.json", "drops.md", "AFAZERES.md", "ERROS.md", "CONTINUAR.md", "MORTES.md", "PENDENTE.md", "MELHORIAS.md",
    "PLANO_BOSSES.md", "BOSSES.md", "REGRAS.md", "CLAUDE.md", "MANUAL.md", "equipamento_regras.md", "feedback.md", "partys.json",
    "precos.csv",
}
# a cópia pública vai sem IA (dono, 21/12): o bot destrava tela pela regra de obstaculos.py
FORA |= {"ia.py", "ia_local.py", "especialista.py", "motor/planejador_ia.py", "app_novo/consertar_local.py",
         "adaptar_ia.py", "app_novo/LEIAME.md", "PROPOSTA_HUB.md"}
FORA_PASTAS = ("conhecimento/revisoes/", "banco/", "docs/", "simulador/", ".mypy_cache/")
FORA_CONHECIMENTO = {"conjuntos.json"}
TROCAS = [
    (r'"preparo_completo": false', '"preparo_completo": false'),      # armas, compras e imbuements são do dono
    (r"Personagem EK", "Personagem EK"), (r"Personagem ED", "Personagem ED"), (r"Personagem MS", "Personagem MS"), (r"Personagem MS", "Personagem MS"),
    (r"Personagem RP", "Personagem RP"), (r"Conta FARM", "Conta FARM"), (r"FARM", "FARM"), (r"Farm", "Farm"), (r"\bRafael\b", "o dono"),
]


README = r"""# Hubs Idle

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
"""


def git(*args, cwd=AQUI):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")


def arquivos():
    saida = git("ls-files").stdout.splitlines()
    for rel in saida:
        p = rel.replace("\\", "/")
        if p in FORA or p.startswith(FORA_PASTAS) or (p.startswith("conhecimento/") and p.split("/")[-1] in FORA_CONHECIMENTO):
            continue
        if p.startswith("conhecimento/") and p.endswith(".md") and p != "conhecimento/magias.md":
            continue
        yield p


def main(enviar):
    if DESTINO.exists():
        for f in DESTINO.iterdir():
            if f.name != ".git":
                shutil.rmtree(f) if f.is_dir() else f.unlink()
    DESTINO.mkdir(exist_ok=True)
    trocados = 0
    for rel in arquivos():
        origem, alvo = AQUI / rel, DESTINO / rel
        alvo.parent.mkdir(parents=True, exist_ok=True)
        if origem.suffix.lower() in {".py", ".cs", ".ps1", ".bat", ".md", ".json", ".csv", ".js"}:
            texto = origem.read_text(encoding="utf-8-sig")
            novo = texto
            for padrao, troca in TROCAS:
                novo = re.sub(padrao, troca, novo)
            trocados += novo != texto
            alvo.write_bytes((b"\xef\xbb\xbf" if origem.read_bytes()[:3] == b"\xef\xbb\xbf" else b"") + novo.encode("utf-8"))
        else:
            shutil.copy2(origem, alvo)
    (DESTINO / "README.md").write_text(README, encoding="utf-8")
    print(f"copiados {sum(1 for _ in DESTINO.rglob('*') if _.is_file() and '.git' not in _.parts)} arquivos; {trocados} com nomes trocados")
    if not enviar:
        return
    if not (DESTINO / ".git").exists():
        git("init", "-b", "main", cwd=DESTINO)
    git("add", "-A", cwd=DESTINO)
    r = git("-c", "user.name=rafaelfrancogontijo", "-c", "user.email=rafaelfrancogontijo@users.noreply.github.com",
            "commit", "-m", "Atualiza a cópia pública\n\nCo-Authored-By: Claude Sonnet 5.6 <noreply@anthropic.com>", cwd=DESTINO)
    print(r.stdout.strip()[:200] or r.stderr.strip()[:200])
    print(git("push", "-u", "origin", "main", cwd=DESTINO).stderr.strip()[-200:])


if __name__ == "__main__":
    main("--enviar" in sys.argv)
