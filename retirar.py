"""Retira do depot para a Bolsa todo o estoque de um item.

Uso: python retirar.py <CHAR> "<item>" ["<item>" ...]
"""
from __future__ import annotations

import json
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


# A Bolsa dentro da janela do depot, na mesma ordem em que inventario.ler_slots lê os nomes
PILHAS = r"""[...document.querySelectorAll('.depot-satchel-grid .slot')].filter(e => e.querySelector('canvas') && e.getBoundingClientRect().width)
  .map(e => { const r = e.getBoundingClientRect(); return {x: r.x + r.width/2, y: r.y + r.height/2} })"""
GUARDAR_X = r"""(() => { const b = [...document.querySelectorAll('.context-menu button')].find(b => b.innerText.trim().startsWith('Guardar x'));
  if (!b) return false; b.click(); return true; })()"""
CAMPO = r"""(() => { const i = document.querySelector('.move-amount-dialog .num-field-input'); if (!i) return false; i.focus(); i.select(); return true; })()"""
# só confirma se a caixa for do item certo e o botão disser exatamente a quantidade pedida
CONFIRMAR = r"""((nome, n) => { const b = document.querySelector('.move-amount-confirm');
  const item = document.querySelector('.move-amount-item')?.innerText.toLowerCase() || '';
  if (!item.startsWith(nome + ' ×') || !b || b.disabled || b.innerText.replace(/\D/g, '') !== String(n)) return false;
  b.click(); return true; })(%s, %d)"""
# clique por dentro da página: o do mouse não chega nas telas escondidas do Hub
CLICAR_PILHA = r"""((n) => { const s = [...document.querySelectorAll('.depot-satchel-grid .slot')].filter(e => e.querySelector('canvas') && e.getBoundingClientRect().width)[n];
  if (!s) return false; const a = s.querySelector('canvas'), r = a.getBoundingClientRect();
  const o = {bubbles: true, cancelable: true, clientX: r.x + r.width/2, clientY: r.y + r.height/2, button: 0, pointerType: 'mouse'};
  for (const t of ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click']) a.dispatchEvent(new (t.startsWith('pointer') ? PointerEvent : MouseEvent)(t, o));
  return true; })(%d)"""
TITULO_MENU = "(document.querySelector('.context-menu strong')?.innerText || '').toLowerCase()"
# a busca do depot filtra também a Bolsa: com texto sobrando, só parte das pilhas aparece
LIMPAR_BUSCA = r"""(() => { const i = document.querySelector('.depot-window .depot-search input');
  if (i && i.value) { i.value = ''; i.dispatchEvent(new Event('input', {bubbles: true})); } })()"""
SEM_MENU = "document.querySelector('.move-amount-cancel')?.click(); document.querySelectorAll('.context-backdrop').forEach(e => e.click())"


def abrir_depot(pagina: Pagina) -> bool:
    if not pagina.js(BUSCA):
        fechar_janelas(pagina)
        time.sleep(1)
        pagina.js("document.querySelector('.hud-city-action.hud-depot').click()")
        time.sleep(2)
    return bool(pagina.js(BUSCA))


def limite(nome: str, manter: dict) -> int:
    return int(manter.get(nome.lower(), manter.get("padrao", 60)))


def guardar_excesso(pagina: Pagina, manter: dict) -> list[str]:
    """Dono (22/12): na Bolsa ficam no máximo 60 de cada item (might ring 100, stone skin amulet 50); o resto vai ao depot."""
    from motor.inventario import ler_slots
    feitos: list[str] = []
    fechar_janelas(pagina)
    time.sleep(0.5)
    if not abrir_depot(pagina):
        return ["AVISO: depot não abriu, excedente não guardado"]
    pagina.js(LIMPAR_BUSCA)
    time.sleep(0.8)
    recusados: set[str] = set()                          # o jogo não deixa guardar (tokens): segue com os outros
    for _ in range(30):                                  # uma pilha por volta: a Bolsa se rearruma
        pagina.js(SEM_MENU)
        lidos = ler_slots(pagina, ".depot-satchel-grid .slot")
        pontos = pagina.js(PILHAS)
        if len(lidos) != len(pontos) or any(not i["nome"] for i in lidos):
            feitos.append("AVISO: não li a Bolsa inteira, excedente não guardado")
            break
        total: dict[str, int] = {}
        for i in lidos:
            total[i["nome"].lower()] = total.get(i["nome"].lower(), 0) + i["qtd"]
        alvo = next(((n, i) for n, i in enumerate(lidos) if i["qtd"] > 1 and i["nome"].lower() not in recusados
                     and total[i["nome"].lower()] > limite(i["nome"], manter)), None)
        if alvo is None:
            break
        n, item = alvo
        nome = item["nome"].lower()
        sobra = min(item["qtd"], total[nome] - limite(nome, manter))
        pagina.js(CLICAR_PILHA % n)
        time.sleep(1)
        if not str(pagina.js(TITULO_MENU)).startswith(nome + " ×") or not pagina.js(GUARDAR_X):
            feitos.append(f"AVISO: {nome}: o jogo não mostrou 'Guardar x', fica na Bolsa")
            recusados.add(nome)
            continue
        time.sleep(1)
        if not pagina.js(CAMPO):
            feitos.append(f"AVISO: {nome}: não abriu a caixa de quantidade")
            break
        pagina.chamar("Input.insertText", text=str(sobra))
        time.sleep(0.8)
        if not pagina.js(CONFIRMAR % (json.dumps(nome), sobra)):
            feitos.append(f"AVISO: {nome}: a quantidade não conferiu, nada guardado")
            break
        time.sleep(1.5)
        feitos.append(f"{nome}: guardei {sobra} no depot, ficam {total[nome] - sobra}")
    pagina.js(SEM_MENU)
    fechar_janelas(pagina)
    return feitos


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
