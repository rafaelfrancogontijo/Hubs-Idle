"""Mede o dano da varinha/rod de um char na caçada: equipa, espera e lê a linha "Wand / rod" do
Analisador de caçada do RP (premium). Uso: python varinhas.py MS "Personagem MS" 240 "dream blossom staff" ...
Ao terminar fica equipada a última da lista. Só funciona com o analisador aberto no RP.
"""
import re
import sys
import time

import bosses
import hunt
from itens import equipados

CLICAR = r"""((t) => { const b = [...document.querySelectorAll('button, [role=tab], span, div')].find(e => e.getBoundingClientRect().width
  && !e.children.length && e.textContent.trim().toUpperCase() === t); if (!b) return false; b.click(); return true; })(%s)"""
LINHA = r"""((nome) => { const e = [...document.querySelectorAll('.dps-row')].find(e => e.getBoundingClientRect().width && e.innerText.includes(nome));
  if (!e) return null; const r = e.getBoundingClientRect(); return [r.right - 12, r.y + r.height / 2]; })(%s)"""


def numero(texto, sufixo):
    return float(texto.replace(".", "").replace(",", ".")) * {"": 1, "k": 1e3, "kk": 1e6}[sufixo]


def ler(rp, nome):
    """(segundos de sessão, dano da varinha, dano total) do char, ou None."""
    rp.js(CLICAR % "'‹'")                          # volta à lista, se estiver no detalhe de alguém
    time.sleep(0.5)
    rp.js(CLICAR % "'DANO CAUSADO'")
    time.sleep(1.5)
    r = rp.js(LINHA % repr(nome))                  # lista da party: abre o detalhe do char
    if r:
        for t in ("mouseMoved", "mousePressed", "mouseReleased"):
            rp.chamar("Input.dispatchMouseEvent", type=t, x=r[0], y=r[1],
                      button="none" if t == "mouseMoved" else "left", clickCount=1)
        time.sleep(1.5)
    texto = rp.js("document.body.innerText")
    bloco = texto[texto.find("Analisador de caçada"):]
    if nome not in bloco[:200]:
        return None
    relogio = re.search(r"(\d+):(\d+):(\d+)", bloco)
    total = re.search(r"Total:\s*([\d.,]+)(k{0,2})", bloco)
    wand = re.search(r"Wand / rod\s*([\d.,]+)(k{0,2})", bloco)
    if not relogio or not total:
        return None
    h, m, s = map(int, relogio.groups())
    return h * 3600 + m * 60 + s, numero(*wand.groups()) if wand else 0, numero(*total.groups())


if __name__ == "__main__":
    c, nome, espera = sys.argv[1], sys.argv[2], int(sys.argv[3])
    b = hunt.Hunt(print)
    b.log = print
    b.conectar()
    rp = b.abas["RP"]
    for arma in sys.argv[4:]:
        bosses.equipar(b, c, arma)
        time.sleep(3)
        if arma not in {i["nome"].lower() for i in equipados(b.abas[c])}:
            print(f"{arma}: não ficou equipada", flush=True)
            continue
        antes = ler(rp, nome)
        time.sleep(espera)
        depois = ler(rp, nome)
        if not antes or not depois or depois[0] <= antes[0]:
            print(f"{arma}: não consegui ler o analisador ({antes} {depois})", flush=True)
            continue
        seg = depois[0] - antes[0]
        print(f"{arma}: varinha {(depois[1] - antes[1]) / seg:.0f} por segundo, total do {c} "
              f"{(depois[2] - antes[2]) / seg:.0f} por segundo, em {seg}s; "
              f"continua equipada: {arma in {i['nome'].lower() for i in equipados(b.abas[c])}}", flush=True)
