"""Ferramenta de exploração: clica em UM botão pelo texto/título e salva a tela resultante.

Uso: python explorar.py <CHARS separados por vírgula> <etapa> [--clicar "texto" | --seletor "css"]
"""
import argparse
import json
import pathlib
import time

from cdp import Pagina, listar_paginas
from mapear import ELEMENTOS

CHARS = {"EK": "Personagem EK", "RP": "Personagem RP", "ED": "Personagem ED", "MS": "Personagem MS"}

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
        # Em grupo, a tela de um char mostra os outros: o dono fica guardado na própria aba.
        # O cabeçalho diz de quem é a tela; a memória da aba cobre os momentos sem cabeçalho.
        topo = (p.js("document.querySelector('.header-character-name')?.textContent") or "").strip()
        dono = next((c for c, nome in CHARS.items() if nome == topo), None) \
            or p.js("sessionStorage.getItem('bot_char')") or (donos[0] if len(donos) == 1 else None)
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
