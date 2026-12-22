"""Quanto cada golpe REALMENTE causou no boss, por personagem (dono, 22/12: decidir pelos danos do time).

Vem do registro de Combate de cada luta. Substitui o número da tabela na hora de ordenar os conjuntos quando
o golpe já foi visto pelo menos MINIMO vezes.
"""
from __future__ import annotations

from pathlib import Path

import arquivo_seguro
import resist

PASTA = Path(__file__).resolve().parent / "conhecimento"
ARQUIVO = PASTA / "dano_magias.json"          # {"EK|Annihilation": {"dano": soma, "usos": n}}
MINIMO = 8


def registrar(linhas: dict, boss: str, arquivo: Path = ARQUIVO) -> int:
    """linhas = {char: linhas do registro}. Só conta o boss e as cápsulas dele. Devolve quantos usos entraram."""
    nomes = arquivo_seguro.ler(PASTA / "palavras_magias.json", {})
    novos: dict = {}
    for c, ls in linhas.items():
        horas: list = []
        golpes = resist.nivelar(resist.golpes(ls, c, guardar=False, horas=horas), horas, boss)
        for (_, acao, _e, alvo, dano), t in zip(golpes, horas):
            if not dano or acao == "ataque" or not (alvo.lower() == boss.lower() or "capsule" in alvo.lower()):
                continue
            soma = novos.setdefault(f"{c}|{nomes.get(acao, acao)}", [0, set()])
            soma[0] += dano
            soma[1].add(t // 500)
    with arquivo_seguro.travado(arquivo):
        dados = arquivo_seguro.ler(arquivo, {})
        for chave, (soma, usos) in novos.items():
            d = dados.setdefault(chave, {"dano": 0, "usos": 0})
            d["dano"] += soma
            d["usos"] += len(usos)
        arquivo_seguro.gravar(arquivo, dados)
    return sum(len(u) for _, u in novos.values())


def dano(c: str, nome: str, padrao: float, arquivo: Path = ARQUIVO) -> float:
    d = arquivo_seguro.ler(arquivo, {}).get(f"{c}|{nome}")
    return d["dano"] / d["usos"] if d and d["usos"] >= MINIMO else padrao
