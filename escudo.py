"""Magic Shield do ED e do MS em todos os conjuntos:
- bosses / hitkill: `Você Magic shield menor ou igual a 100 %` (e opção de desligar Strong Haste no boss).
- caçada segura: `Você HP menor ou igual a 90 %`.

Uso: python escudo.py ler                        (só lê: ligado? com quais condições?)
     python escudo.py arrumar [CHAR "conjunto"]  (boss: Magic shield <= 100%)
     python escudo.py cacada CHAR "conjunto"     (volta a condição: HP <= 90%)
"""
from __future__ import annotations

import json
import sys
from typing import Any

import cofre
import conjunto as k
from cdp import Pagina
from explorar import contas
from motor import escudo as _escudo

SEMPRE_FORA = ("builder", "save")
NA_CACADA = _escudo.NA_CACADA_SEGURA
NOS_BOSSES = _escudo.NOS_BOSSES_SHIELD


def nomes(p: Pagina) -> list[str]:
    """Só os conjuntos: o menu termina numa linha de traços seguida de comandos (excluir, limpar, importar)."""
    todos: list[str] = list(k.opcoes(p) or [])
    fim = next((i for i, t in enumerate(todos) if t.startswith("─")), len(todos))
    return [t for t in todos[:fim] if t not in SEMPRE_FORA]


def casas_do_escudo(p: Pagina) -> list[tuple[int, str]]:
    return _escudo.casas_do_escudo(p)


def ler(p: Pagina, conjunto: str) -> list[dict[str, Any]]:
    return _escudo.ler(p, conjunto)


def arrumar(p: Pagina, conjunto: str, sempre: bool = True, desligar_haste: bool = False, limite: int | None = None) -> bool:
    """sempre=True (boss/hitkill): Magic shield <= 100%. False (caçada segura): HP <= limite (padrão 90%)."""
    return _escudo.configurar_escudo(
        p,
        conjunto,
        modo_boss=sempre,
        limite=None if sempre else limite,
        desligar_haste=desligar_haste,
    )


if __name__ == "__main__":
    abas = contas()
    if sys.argv[1:2] in (["arrumar"], ["cacada"]):
        sempre = sys.argv[1] == "arrumar"
        alvos = [(sys.argv[2], sys.argv[3])] if len(sys.argv) > 3 else [(c, n) for c in ("ED", "MS") for n in nomes(abas[c])]
        for c, conjunto in alvos:
            p = abas[c]
            usado = k.em_uso(p)
            desligar_h = sempre and conjunto.startswith("B ")
            ok = arrumar(p, conjunto, sempre, desligar_haste=desligar_h)
            k.usar(p, "Default")          # reescolher faz a barra em uso receber o conjunto salvo
            k.usar(p, usado)
            if ok and k.usar(p, conjunto):
                cofre.anotar_codigo(p, c, conjunto)      # o código guardado tem de ser o novo
            k.usar(p, usado)
            desc = "Magic shield <= 100%" if sempre else "HP <= 90%"
            print(f"{c}: {conjunto}: {desc if ok else 'NÃO FICOU, conferir'}", flush=True)
        sys.exit()
    for c in ("ED", "MS"):
        p = abas[c]
        antes = k.em_uso(p)
        print("=====", c, "| em uso:", antes, "| conjuntos:", nomes(p))
        for conjunto in nomes(p):
            print(f"{conjunto}: {json.dumps(ler(p, conjunto), ensure_ascii=False) or '[]'}")
        k.usar(p, antes)
