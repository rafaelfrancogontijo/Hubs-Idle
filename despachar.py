"""Despacha o loot de quem está na cidade (grátis e sem CD), com as marcações salvas no jogo."""
from __future__ import annotations

import time
from typing import Any

from cdp import Pagina
from explorar import contas

# O jogo mantém botões e janelas fechados escondidos na página: só vale o que está visível.
VISIVEL = "(s => (document.querySelector(s)?.getBoundingClientRect().width || 0) > 0)"
NA_CIDADE = f"{VISIVEL}('.hud-temple') && !{VISIVEL}('#nav-leave-hunt')"
ABERTA = f"{VISIVEL}('.quick-sell-window')"
CONFIRMAR = r"""
(() => { const b = document.querySelector('.quick-sell-confirm');
  if (!b || b.disabled) { document.querySelector('#quick-sell-close, .quick-sell-cancel')?.click(); return 'nada para despachar'; }
  const t = b.innerText.trim(); b.click(); return t; })()
"""


def despachar(pagina: Pagina) -> str:
    if not pagina.js(NA_CIDADE):
        return "fora da cidade, não despachado"
    if not pagina.js(ABERTA):
        pagina.js("document.querySelector('.hud-city-action.hud-quick-sell').click()")
        time.sleep(1.5)
        if not pagina.js(ABERTA):
            return "nada para despachar"
    return pagina.js(CONFIRMAR)


if __name__ == "__main__":
    import hunt as _hunt                         # à mão também guarda e confere antes de vender
    hunt_mod: Any = _hunt
    bot: Any = hunt_mod.Hunt(print)
    bot.log = print
    bot.conectar()
    for char in hunt_mod.CHARS:
        if bot.pode_despachar(char):
            print(f"{char}: {despachar(bot.abas[char])}")
