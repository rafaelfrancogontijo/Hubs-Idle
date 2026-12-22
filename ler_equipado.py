"""Lê pelo painel do inventário (vale em qualquer lugar, só olha) o que cada char desta party usa e os espaços de
imbuement. A janela Imbuements chama ao abrir: assim ela não mostra espaços genéricos antes do bot ir à cidade."""
from __future__ import annotations

import os
import re
import sys
import time
from pathlib import Path

os.environ.setdefault("HUNTERA_PORTA", "9223")        # as telas são as do Hub

import arquivo_seguro
import explorar
import figuras_jogo
import imbuir

LUGARES = (("helmet", r"helmet|hat\b|mask|hood|crown"), ("armor", r"armor|robe|mail\b|jacket|coat|tunic|cape"),
           ("shield", r"shield|spellbook|quiver|folio"), ("boots", r"boots|shoes|sandals|sneakers"),
           ("backpack", r"backpack|\bbag\b"))


def lugar(item: str) -> str:
    return next((chave for chave, padrao in LUGARES if re.search(padrao, item, re.I)), "weapon")


def converter(painel: list[dict]) -> list[dict]:
    itens = []
    for linha in painel or []:
        nome, chave = linha.get("item") or "", lugar(linha.get("item") or "")
        slots = [{"slot": f"{chave}#{n}", "texto": s.split(": ", 1)[-1]} for n, s in enumerate(linha.get("slots") or [])]
        if nome and slots:
            itens.append({"nome": nome, "slots": slots})
    return itens


def main() -> None:
    if (Path(__file__).parent / "conhecimento" / "ocupado.flag").exists():
        return                                           # boss em andamento: não encosta
    for char, p in explorar.contas(False).items():
        lidos = converter(p.js(imbuir.PAINEL_IMBUEMENTS))
        if not lidos:
            continue
        with arquivo_seguro.travado(imbuir.EQUIPAMENTOS):
            dados = arquivo_seguro.ler(imbuir.EQUIPAMENTOS, {})
            dados.setdefault("chars", {})[char] = lidos
            dados.setdefault("lido", {})[char] = int(time.time())
            arquivo_seguro.gravar(imbuir.EQUIPAMENTOS, dados)
        print(char, ", ".join(f"{i['nome']} ({len(i['slots'])})" for i in lidos))
        try:                                              # figura que falta: baixa do jogo, a janela fica sem buraco
            figuras_jogo.gerar([i["nome"] for i in lidos])
        except Exception as erro:
            print(f"figuras: {erro}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
