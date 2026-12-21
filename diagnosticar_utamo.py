"""SÓ LEITURA: mostra, para ED e MS, a ordem das habilidades de cada conjunto e a regra do Magic Shield.

Serve para achar o que disputa o cooldown de suporte com o Utamo (Strong Haste e outras).
Uso (bot desligado, Hub aberto):  python diagnosticar_utamo.py
Não grava nada no jogo.
"""
from __future__ import annotations

import os

os.environ.setdefault("HUNTERA_PORTA", "9223")
import conjunto as k                     # noqa: E402
import escudo                            # noqa: E402
from explorar import contas              # noqa: E402


def main() -> None:
    abas = contas()
    for c in ("ED", "MS"):
        p = abas[c]
        antes = k.em_uso(p)
        print(f"===== {c} | em uso: {antes}")
        for nome in escudo.nomes(p):
            k.abrir(p, nome)
            grade = list(k.grade(p) or [])
            k.fechar(p)
            print(f"-- {nome}")
            for i, titulo in enumerate(grade):
                print(f"   {i:2d}  {titulo}")
            print(f"   regra do escudo: {escudo.ler(p, nome)}")
        k.usar(p, antes)                 # volta ao conjunto que estava


if __name__ == "__main__":
    main()
