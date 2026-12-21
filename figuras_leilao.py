"""Pega no leilão a figura dos itens de drops.md que ainda não têm. Só busca: não abre compra nem venda.

Funciona até na caçada. Uso: python figuras_leilao.py [CHAR]   (padrão MS)
"""
import base64
import json
import sys
import time

import raros
from comprar import clicar
from explorar import CLICAR, contas
from figuras import faltando
from leilao import FOCAR
from painel import icone_de
from retirar import fechar_janelas

PEGAR = "(async (nome) => {" + raros.FIGURA + r"""
  const e = [...document.querySelectorAll('.market-item')].find(e => e.getBoundingClientRect().width
    && e.innerText.split('\n')[0].trim().toLowerCase() === nome);
  const c = e && e.querySelector('canvas');
  if (!c) return '';
  e.scrollIntoView({block: 'center'}); await new Promise(r => setTimeout(r, 600));
  return await figura(c); })(%s)"""


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    p = contas()[sys.argv[1] if sys.argv[1:] else "MS"]
    nomes = sorted(faltando())
    if not nomes:
        sys.exit("nenhum item sem figura")
    fechar_janelas(p)
    time.sleep(1)
    clicar(p, "#nav-store")
    time.sleep(2)
    p.js(CLICAR % (json.dumps("LEILÃO"), '""'))
    time.sleep(2)
    try:
        for nome in nomes:
            if not p.js(FOCAR):
                print("não consegui usar a busca do leilão")
                break
            p.js("document.activeElement.select && document.activeElement.select()")
            p.chamar("Input.insertText", text=nome)
            time.sleep(2)
            figura = p.js(PEGAR % json.dumps(nome.lower()))
            if not figura:
                print(f"{nome}: não achei a figura")
                continue
            caminho = icone_de(nome)
            caminho.parent.mkdir(parents=True, exist_ok=True)
            caminho.write_bytes(base64.b64decode(figura.split(",", 1)[1]))
            print(f"{nome}: figura salva ({caminho.stat().st_size} bytes)")
    finally:
        fechar_janelas(p)
