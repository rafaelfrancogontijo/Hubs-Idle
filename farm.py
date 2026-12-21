"""A conta FARM, só para experimentos (liberada pelo dono em 13/12). O bot do dia a dia não a usa."""
import cdp
from explorar import CHARS, acordar

NOME = "Farmzim Farm"


def conta():
    """A página cujo cabeçalho é o da FARM. Nunca devolve um dos quatro."""
    for info in cdp.listar_paginas():
        p = cdp.Pagina(info["webSocketDebuggerUrl"])
        nome = (p.js("document.querySelector('.header-character-name')?.textContent") or "").strip()
        if nome == NOME and nome not in CHARS.values():
            acordar(p)
            return p
        p.fechar()
    raise RuntimeError("não achei a conta FARM aberta no Idle Labs")
