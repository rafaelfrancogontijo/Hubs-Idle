"""Imbuements que o dono escolheu na janela do Hub, por personagem e por alvo.

conhecimento/imbuements_escolha.json:
  {char: {alvo: [{"slot": "weapon#0", "linha": "Strike", "nivel": "Powerful", "horas": 20}]}}
  alvo: "cacadas" (todas), "cacada:<nome>", "bosses" (todos) ou "boss:<nome>".
O alvo específico vale por cima do geral. Sem nenhum dos dois, o bot segue o config.json.
"""
from __future__ import annotations

from pathlib import Path

import arquivo_seguro

ARQUIVO = Path(__file__).resolve().parent.parent / "conhecimento" / "imbuements_escolha.json"
NIVEIS = ("Basic", "Intricate", "Powerful")
HORAS_BASE = 20                              # o jogo vende em múltiplos de 20h


def escolha_para(plano: dict, char: str, tipo: str, nome: str) -> list | None:
    """Lista escolhida para (char, "cacada"|"boss", nome); [] = o dono não quer nenhum; None = sem escolha."""
    doc = plano.get(char) or {}
    for alvo in (f"{tipo}:{nome}", "cacadas" if tipo == "cacada" else "bosses"):
        if alvo in doc:
            return [i for i in doc[alvo] if valido(i)]
    return None


def valido(item: dict) -> bool:
    horas = item.get("horas")
    return (item.get("nivel") in NIVEIS and bool(item.get("linha")) and "#" in str(item.get("slot", ""))
            and isinstance(horas, int) and horas >= HORAS_BASE and horas % HORAS_BASE == 0)


def do_dono(char: str, tipo: str, nome: str, arquivo: Path = ARQUIVO) -> list | None:
    plano = arquivo_seguro.ler(arquivo, {})
    return escolha_para(plano if isinstance(plano, dict) else {}, char, tipo, nome)
