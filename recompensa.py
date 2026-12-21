"""Recompensa diária: EK pega a training sword, os outros a primeira arma da vocação."""
from __future__ import annotations

import time

from cdp import Pagina
from explorar import contas

ESCOLHER = r"""
((querEspada) => {
  if (!document.querySelector('.daily-reward-window')) return 'sem recompensa';
  let cartas = [...document.querySelectorAll('.daily-reward-card:not(.off-vocation)')];
  if (querEspada) cartas = cartas.filter(c => c.innerText.toLowerCase().includes('training sword'));
  if (!cartas.length) return 'carta não encontrada';
  cartas[0].click(); return 'escolhida';
})(%s)
"""
PEGAR = r"""
(() => { const b = document.querySelector('.daily-reward-claim');
  if (!b || b.disabled) return 'botão indisponível';
  b.click(); return 'ok'; })()
"""


def pegar_recompensa(char: str, pagina: Pagina) -> str:
    r = pagina.js(ESCOLHER % ("true" if char == "EK" else "false"))
    if r != "escolhida":
        return r
    time.sleep(1)
    return pagina.js(PEGAR)


if __name__ == "__main__":
    for char, pagina in contas().items():
        print(f"{char}: {pegar_recompensa(char, pagina)}")
