"""Avisos que esperam o OK do dono (22/12): sem a varinha ideal ou sem espaço de imbuement.

conhecimento/pendencias.json: {chave: {"texto": ..., "ok": false}}. O Hub mostra o aviso e grava o ok;
um mesmo caso só é perguntado uma vez.
"""
from __future__ import annotations

from pathlib import Path

import arquivo_seguro

ARQUIVO = Path(__file__).resolve().parent / "conhecimento" / "pendencias.json"


def liberado(chave: str, texto: str, arquivo: Path = ARQUIVO) -> bool:
    """True se o dono já mandou prosseguir; senão deixa o aviso para o Hub mostrar."""
    with arquivo_seguro.travado(arquivo):
        dados = arquivo_seguro.ler(arquivo, {})
        if chave not in dados:
            dados[chave] = {"texto": texto, "ok": False}
            arquivo_seguro.gravar(arquivo, dados)
        return bool(dados[chave].get("ok"))


def gasto_liberado(chave: str, texto: str, arquivo: Path = ARQUIVO) -> bool:
    """Party com "perguntar antes de gastar": cada OK do dono vale para uma compra só. Sem a opção, libera direto."""
    from explorar import PARTY
    if not PARTY.get("perguntar_gasto"):
        return True
    if not liberado(f"gasto:{chave}", texto, arquivo):
        return False
    with arquivo_seguro.travado(arquivo):
        dados = arquivo_seguro.ler(arquivo, {})
        dados.pop(f"gasto:{chave}", None)
        arquivo_seguro.gravar(arquivo, dados)
    return True
