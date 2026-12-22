"""Ferramenta de exploração: clica em UM botão pelo texto/título e salva a tela resultante.

Uso: python explorar.py <CHARS separados por vírgula> <etapa> [--clicar "texto" | --seletor "css"]
"""
import argparse
import json
import pathlib
import re
import time

from cdp import Pagina, listar_paginas
from mapear import ELEMENTOS

# nomes de partida; contas() troca pelo nome lido na tela de cada conta do Hub (cada pessoa tem os seus)
CHARS = {"EK": "Personagem EK", "RP": "Personagem RP", "ED": "Personagem ED", "MS": "Personagem MS"}
TODOS = ("EK", "RP", "ED", "MS")


def bless_completas(texto) -> bool:
    """"7/7", e também "5/5": nem todo char tem as sete. Sem número lido, não está completo."""
    n = re.match(r"(\d+)/(\d+)", texto or "")
    return bool(n) and int(n[1]) >= int(n[2]) > 0


def ler_party(pasta=pathlib.Path(__file__).parent):
    """party.json ao lado do código: a cópia de outra party diz quais telas do Hub são dela. Sem o arquivo, é a party 1."""
    try:
        return json.loads((pasta / "party.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


PARTY = ler_party()                                   # {"contas": {"EK": "FARM"}, "nomes": {...}, "perguntar_gasto": true}
VAGA_DE = {vaga: c for c, vaga in PARTY.get("contas", {}).items()}     # nome da tela no Hub -> função no time
CHARS.update(PARTY.get("nomes", {}))
# as funções que ESTA party tem (a principal tem as quatro): nada pode exigir um personagem que ela não tem
DA_PARTY = tuple(c for c in TODOS if not PARTY.get("contas") or c in PARTY["contas"])
TIME = list(TODOS)          # funções em uso: hunt.conectar() deixa só as contas logadas
TEM_JOGAR = r"""[...document.querySelectorAll('button')].some(e => /^jogar$/i.test(e.innerText.trim()) && e.getBoundingClientRect().width)"""

CLICAR = r"""
((alvo, seletor) => {
  const visivel = e => { const r = e.getBoundingClientRect(); return r.width && r.height; };
  const nomes = e => [e.innerText, e.title, e.getAttribute('aria-label')]
    .map(s => (s || '').trim().replace(/\s+/g, ' ').toLowerCase());
  const lista = seletor ? [...document.querySelectorAll(seletor)].filter(visivel)
    : [...document.querySelectorAll('button,a,[role=button],[role=tab]')]
        .filter(e => visivel(e) && nomes(e).includes(alvo.toLowerCase()));
  if (lista.length !== 1) return 'encontrados: ' + lista.length;
  lista[0].click(); return 'ok';
})(%s, %s)
"""


def acordar(pagina):
    """Tela escondida congela e o bot lê vida velha: pede para o navegador tratá-la como ativa.
    Vale só enquanto esta ligação do bot estiver aberta."""
    pagina.chamar("Emulation.setFocusEmulationEnabled", enabled=True)
    pagina.chamar("Page.setWebLifecycleState", state="active")


def contas(acordado=True):
    """Liga cada char à sua aba pelo nome que aparece na tela. A conta FARM não é acordada nem clicada."""
    achadas = {}
    for alvo in listar_paginas():
        p = Pagina(alvo["webSocketDebuggerUrl"])
        texto = p.js("document.body.innerText") or ""
        donos = [c for c, nome in CHARS.items() if nome in texto]
        # O Hub marca em cada tela o nome da conta (EK, RP, ED, MS, FARM): vale mais que o nome do personagem.
        vaga = p.js("sessionStorage.getItem('hub_conta')")
        if VAGA_DE:                             # outra party: só as telas dela
            if vaga not in VAGA_DE:
                p.fechar()
                continue
            vaga = VAGA_DE[vaga]
        elif vaga and vaga not in CHARS:        # FARM e outras contas: o bot principal não toca
            p.fechar()
            continue
        # Em grupo, a tela de um char mostra os outros: o dono fica guardado na própria aba.
        # O cabeçalho diz de quem é a tela; a memória da aba cobre os momentos sem cabeçalho.
        topo = (p.js("document.querySelector('.header-character-name')?.textContent") or "").strip()
        dono = vaga or next((c for c, nome in CHARS.items() if nome == topo), None) \
            or p.js("sessionStorage.getItem('bot_char')") or (donos[0] if len(donos) == 1 else None)
        # tela de login não conta: a conta só entra no time se está no jogo, já esteve, ou está na escolha de personagem
        if vaga and not topo and not p.js("sessionStorage.getItem('bot_char')") and not p.js(TEM_JOGAR):
            p.fechar()
            continue
        if vaga and topo:
            CHARS[vaga] = topo                  # no mesmo dicionário: quem importou CHARS enxerga o nome novo
        if dono:
            p.js("sessionStorage.setItem('bot_char', %s)" % json.dumps(dono))
            achadas[dono] = p
            if acordado:
                try:
                    acordar(p)
                except RuntimeError as erro:          # sem isso o bot ainda funciona, só lê atrasado
                    print(f"{dono}: não consegui acordar a tela: {erro}")
        else:
            p.fechar()
    return achadas


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("chars")
    ap.add_argument("etapa")
    ap.add_argument("--clicar", default="")
    ap.add_argument("--seletor", default="")
    a = ap.parse_args()
    abas = contas()
    for char in a.chars.split(","):
        p = abas.get(char)
        if not p:
            print(f"{char}: aba não encontrada")
            continue
        if a.clicar or a.seletor:
            print(f"{char}: clique ->", p.js(CLICAR % (json.dumps(a.clicar), json.dumps(a.seletor))))
            time.sleep(3)
        pasta = pathlib.Path(__file__).parent / "mapa" / a.etapa / char
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / "texto.txt").write_text(p.js("document.body.innerText") or "", encoding="utf-8")
        (pasta / "elementos.txt").write_text(p.js(ELEMENTOS) or "", encoding="utf-8")
        (pasta / "tela.png").write_bytes(p.screenshot())
        print(f"{char}: salvo")
