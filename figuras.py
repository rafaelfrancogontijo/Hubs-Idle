"""Busca a figura dos itens de drops.md que ainda não têm: Bolsa, Mochila e depois o depot.

Só roda com o char na cidade. Não retira, não move e não vende nada.
Uso: python figuras.py            (todos os que faltam)
     python figuras.py "arcane staff"   (um só, para testar)
"""
import base64
import json
import sys
import time

import raros
from despachar import NA_CIDADE
from explorar import contas
from painel import DROPS, icone_de
from retirar import BUSCA, fechar_janelas

FIGURA_DO_DEPOT = "(async () => {" + raros.FIGURA + r"""
  const s = [...document.querySelectorAll('.depot-grid .slot')].filter(e => e.getBoundingClientRect().width);
  if (s.length !== 1) return {n: s.length, figura: ""};
  const c = s[0].querySelector('canvas');
  return {n: 1, figura: c ? await figura(c) : ""}; })()"""


def faltando():
    """{item: char} dos itens da lista que ainda não têm figura."""
    saida = {}
    for linha in DROPS.read_text(encoding="utf-8").splitlines():
        col = [c.strip() for c in linha.strip("|").split("|")]
        if len(col) >= 7 and col[1] in ("EK", "RP", "ED", "MS") and not icone_de(col[2]).exists():
            saida[col[2]] = col[1]
    return saida


def do_depot(pagina, nome):
    fechar_janelas(pagina)
    time.sleep(1)
    pagina.js("document.querySelector('.hud-city-action.hud-depot').click()")
    time.sleep(2)
    try:
        if not pagina.js(BUSCA):
            return "depot não abriu"
        pagina.chamar("Input.insertText", text=nome)
        time.sleep(1.5)
        r = pagina.js(FIGURA_DO_DEPOT)
        if not r["figura"]:
            return f"{r['n']} resultados no depot, sem figura"
        caminho = icone_de(nome)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_bytes(base64.b64decode(r["figura"].split(",", 1)[1]))
        return "figura salva (está no depot)"
    finally:
        fechar_janelas(pagina)


def main(quais):
    itens = {n: c for n, c in faltando().items() if not quais or n in quais}
    if not itens:
        print("nenhum item sem figura")
        return
    abas = contas()
    for nome, dono in itens.items():
        # o dono da lista vai primeiro; o item pode ter mudado de char
        for c in [dono] + [x for x in abas if x != dono]:
            p = abas.get(c)
            if not p or not p.js(NA_CIDADE):
                print(f"{c}: fora da cidade, não mexi")
                continue
            if not raros.salvar_icones(p, {nome}):
                print(f"{nome}: figura salva (com {c}, na Bolsa ou Mochila)")
                break
            r = do_depot(p, nome)
            print(f"{nome}: {c}: {r}")
            if r.startswith("figura salva"):
                break


if __name__ == "__main__":
    main(sys.argv[1:])
