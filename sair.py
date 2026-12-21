"""Tira o grupo da caçada, começando pelo líder (EK). Uso: python sair.py"""
from __future__ import annotations

import time
from typing import Mapping

from cdp import Pagina, juntos
from explorar import contas

CACANDO = r"""(() => { const b = document.querySelector('#nav-leave-hunt');
  return !!b && b.getBoundingClientRect().width > 0; })()"""
SAIR = r"""(() => { const b = document.querySelector('#nav-leave-hunt');
  if (b && b.getBoundingClientRect().width) b.click(); })()"""


def sair(abas: Mapping[str, Pagina]) -> list[str]:
    """Devolve a lista de chars que continuam caçando (vazia = todos na cidade)."""
    if "EK" in abas and abas["EK"].js(CACANDO):
        abas["EK"].js(SAIR)
    outros = [c for c in ("RP", "ED", "MS") if c in abas]
    juntos(outros, lambda c: abas[c].js(CACANDO) and abas[c].js(SAIR))
    fim = time.monotonic() + 8.0
    while True:
        estados = juntos(abas.keys(), lambda c: abas[c].js(CACANDO))
        sobrando = [c for c, v in estados.items() if v]
        if not sobrando or time.monotonic() >= fim:
            return sobrando
        time.sleep(0.25)


if __name__ == "__main__":
    abas = contas()
    sobrando = sair(abas)
    print("ainda caçando:", sobrando or "ninguém")
    with open("saida.png", "wb") as f:
        f.write(abas["EK"].screenshot())
