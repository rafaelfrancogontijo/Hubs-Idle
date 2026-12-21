"""Zera as estrelas do campo Padrão de TODOS os bosses nas contas do bot (Bosstiary).

Uso: com o Hub aberto e as contas logadas, e o BOT DESLIGADO:  python zerar_estrelas.py
Faz o mesmo caminho do bosses.ativar_bonus, mas põe o valor '0' (Nenhum) e confere depois.
"""
from __future__ import annotations

import os
import time

os.environ.setdefault("HUNTERA_PORTA", "9223")
import hunt as _hunt                                     # noqa: E402
from retirar import fechar_janelas                       # noqa: E402

ZERAR = r"""(() => { const feitos = [];
  for (const s of document.querySelectorAll('.cyclopedia-window select[data-pattern-boss]')) {
    if (s.disabled || s.value === '0') continue;
    const antes = s.value; s.value = '0'; s.dispatchEvent(new Event('change', {bubbles: true}));
    feitos.push(s.dataset.patternBoss + ' (era ' + antes + ')'); }
  return feitos; })()"""
RESTANTES = r"""(() => [...document.querySelectorAll('.cyclopedia-window select[data-pattern-boss]')]
  .filter(s => !s.disabled && s.value !== '0').map(s => s.dataset.patternBoss))()"""


def main() -> None:
    bot = _hunt.Hunt(print)
    bot.log = print
    bot.conectar()
    for c in _hunt.CHARS:
        p = bot.abas[c]
        fechar_janelas(p)
        p.js("document.querySelector('#nav-cyclopedia').click()")
        time.sleep(1.5)
        p.js("[...document.querySelectorAll('.cyclopedia-window button')].find(e => /^bosstiary$/i.test(e.innerText.trim()))?.click()")
        time.sleep(1.5)
        feitos = p.js(ZERAR) or []
        time.sleep(1.0)
        sobrou = p.js(RESTANTES) or []
        print(f"{c}: zerou {len(feitos)} -> {', '.join(feitos) or 'nada a fazer'}")
        if sobrou:
            print(f"{c}: AINDA COM ESTRELA: {', '.join(sobrou)}")
        fechar_janelas(p)


if __name__ == "__main__":
    main()
