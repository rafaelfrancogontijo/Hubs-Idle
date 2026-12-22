"""Lê o "Antes de partir" de cada boss nos chars DESTA party (só lê).

A leitura abre a lista de bosses na tela do jogo e passa por um a um, então é rara: sozinha (sincronizar.py) no máximo
uma vez por dia; pela janela Bosses, a cada 6 horas. A tentativa conta mesmo que falhe, para não repetir sem parar.
"""
from __future__ import annotations

import os
import sys
import time
import types
from pathlib import Path

os.environ.setdefault("HUNTERA_PORTA", "9223")        # as telas são as do Hub

from ler_bestiario import ocupado                      # noqa: E402

TENTATIVA = Path(__file__).parent / "conhecimento" / "bosses_lido.txt"


def main(horas: float = 24) -> None:
    import bosses
    from explorar import contas
    if ocupado() or (TENTATIVA.exists() and time.time() - TENTATIVA.stat().st_mtime < horas * 3600):
        print("recente ou ocupado")
        return
    TENTATIVA.write_text("última tentativa de ler os bosses liberados\n", encoding="utf-8")
    arq = bosses.REQUISITOS
    if arq.exists():
        os.utime(arq, (0, 0))                          # o bot lê uma vez por dia; aqui é a hora de ler de novo
    abas = contas(False)
    try:
        bosses.ler_requisitos(types.SimpleNamespace(abas=abas))
    finally:
        for p in abas.values():                        # nunca deixa a janela do jogo aberta na tela
            try:
                bosses.fechar_janelas(p)
            except Exception as erro:
                print(f"não fechei a janela: {erro}", file=sys.stderr)
    print("lido")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main(6)
