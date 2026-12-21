"""Retira do depot para a Bolsa todo o estoque de um item.

Uso: python retirar.py <CHAR> "<item>" ["<item>" ...]
"""
from __future__ import annotations

import sys
import time

from cdp import Pagina
from explorar import contas

FECHAR = r"""(() => { for (const s of ['.trade-close', '#trade-close', '#depot-close', '#imbue-close', '#hunt-close', '#blessings-close',
  '#forge-close', '#char-close', '#prey-close', '#quick-sell-close', '.quick-sell-cancel', '.quick-sell-close'])
  [...document.querySelectorAll(s)].filter(e => e.getBoundingClientRect().width).forEach(e => e.click());
  // cada janela abre e fecha no mesmo botão do topo: deixar uma aberta faz o próximo clique fechá-la
  [...document.querySelectorAll('.cyclopedia-window button')].find(e => e.getBoundingClientRect().width
    && (e.innerText.trim() === '×' || /fechar/i.test(e.getAttribute('aria-label') || '')))?.click(); })()"""
BUSCA = r"""(() => { const i = document.querySelector('.depot-window .depot-search input');
  if (!i || !i.getBoundingClientRect().width) return false; i.focus(); i.select(); return true; })()"""
SLOTS = r"""[...document.querySelectorAll('.depot-grid .slot')].filter(e => e.getBoundingClientRect().width)
  .map(e => { const r = e.getBoundingClientRect(); return {x: r.x + r.width/2, y: r.y + r.height/2} })"""
RETIRAR = r"""(() => { const e = [...document.querySelectorAll('.context-menu *')]
  .find(x => !x.children.length && /^Retirar tudo/.test(x.innerText.trim()));
  if (!e) return ''; const t = e.innerText.trim(); e.click(); return t; })()"""


def fechar_janelas(pagina: Pagina) -> None:
    pagina.js(FECHAR)


def retirar(pagina: Pagina, item: str) -> str:
    if not pagina.js(BUSCA):
        fechar_janelas(pagina)
        time.sleep(1)
        pagina.js("document.querySelector('.hud-city-action.hud-depot').click()")
        time.sleep(2)
        if not pagina.js(BUSCA):
            return "depot não abriu"
    pagina.chamar("Input.insertText", text=item)
    time.sleep(1.5)
    slots = pagina.js(SLOTS)
    if len(slots) != 1:
        return f"{len(slots)} resultados no depot, nada retirado"
    for tipo in ("mousePressed", "mouseReleased"):
        pagina.chamar("Input.dispatchMouseEvent", type=tipo, x=slots[0]["x"], y=slots[0]["y"],
                      button="left", clickCount=1)
    time.sleep(1)
    feito = pagina.js(RETIRAR)
    time.sleep(1.5)
    if feito:
        return feito
    # Item de quantidade 1 não abre menu: o clique já o manda para a Mochila. Saiu do depot = retirado.
    if not pagina.js(SLOTS):
        return "retirado 1 (foi para a Mochila)"
    return "menu de retirada não apareceu"


if __name__ == "__main__":
    p = contas()[sys.argv[1]]
    for nome in sys.argv[2:]:
        print(f"{sys.argv[1]}: {nome}: {retirar(p, nome)}")
    fechar_janelas(p)
