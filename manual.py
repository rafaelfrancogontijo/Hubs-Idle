"""Escolha à mão de itens e conjunto por caçada (dono, 22/12). O que o dono escolhe vale por cima do automático.

Uso: python manual.py painel          lê Bolsa, itens vestidos e conjuntos salvos (só fora de boss e de luta de boss)
     python manual.py builder EK      abre o editor de conjuntos do jogo na tela daquele personagem
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("HUNTERA_PORTA", "9223")        # as telas são as do Hub

import arquivo_seguro

AQUI = Path(__file__).resolve().parent
ARQUIVO = AQUI / "conhecimento" / "manual.json"            # {caçada: {char: {"itens": [nomes], "conjunto": nome}}}
PAINEL = AQUI / "conhecimento" / "manual_painel.json"
CHARS = ("EK", "RP", "ED", "MS")

CATEGORIAS = (
    ("Anel", ("ring",)),
    ("Colar", ("amulet", "collar", "necklace", "pendant", "scarf", "star of")),
    ("Elmo", ("helmet", "hood", "mask", "hat", "crown", "cap", "coif", "helm")),
    ("Armadura", ("armor", "plate", "robe", "mail", "jacket", "coat", "tunic", "cuirass", "hauberk", "breastplate")),
    ("Calça", ("legs", "leg piece", "kilt", "skirt", "pants", "greaves")),
    ("Bota", ("boots", "sandals", "shoes")),
    ("Escudo ou livro", ("shield", "spellbook", "folio", "scroll of", "tome", "quiver")),
)
ARMA = ("sword", "blade", "axe", "mace", "club", "hammer", "bow", "crossbow", "wand", "rod", "limb", "spear", "star", "dagger",
        "scythe", "staff", "lance", "whip", "cudgel", "chopper", "halberd", "razor", "knife", "slayer", "winterblade", "summerblade")


def categoria(nome: str, texto: str = "") -> str | None:
    """Em que lugar do corpo o item vai; None = não se veste (poção, runa, loot)."""
    n = nome.lower()
    palavras = n.replace("'", " ").split()
    for rotulo, chaves in CATEGORIAS:
        if any(k in palavras or (len(k) > 4 and k in n) for k in chaves):
            return rotulo
    if "Ataque:" in texto or any(k in palavras or (len(k) > 4 and k in n) for k in ARMA):
        return "Arma"
    if "Armadura:" in texto:
        return "Armadura"
    return None


def escolha(local: str, c: str) -> dict:
    return arquivo_seguro.ler(ARQUIVO, {}).get(local, {}).get(c, {})


def _itens(lidos: list, vestido: bool) -> list:
    saida = []
    for x in lidos:
        linhas = str(x.get("nome") or "").strip().split("\n")
        nome, texto = linhas[0].strip(), "\n".join(linhas[1:])
        cat = categoria(nome, texto) if nome else None
        if cat:
            saida.append({"nome": nome, "categoria": cat, "vestido": vestido, "texto": texto})
    return saida


def telas() -> dict:
    """As telas DESTA party (party.json da pasta): a FARM nunca enxerga os chars da principal, e vice-versa."""
    from explorar import PARTY, contas
    time_ = [c for c in CHARS if c in PARTY.get("contas", {})] or list(CHARS)
    return {c: p for c, p in contas(False).items() if c in time_}


def painel() -> str:
    import cofre
    import raros
    from bosses import VIDA, k
    from explorar import PARTY
    from motor import inventario as inv
    time_ = [c for c in CHARS if c in PARTY.get("contas", {})] or list(CHARS)
    abas = telas()
    antigo = arquivo_seguro.ler(PAINEL, {})
    ocupado = ((AQUI / "conhecimento" / "ocupado.flag").exists()       # o bot está mexendo nas telas (boss ou preparo)
               or arquivo_seguro.ler(AQUI / "conhecimento" / "estado.json", {}).get("estado_motor") == "BOSSES")
    if ocupado or len(abas) < len(time_):
        antigo["aviso"] = ("O bot está num boss: mostro a última leitura." if ocupado
                           else "Nem todos os personagens estão abertos: mostro a última leitura.")
        arquivo_seguro.gravar(PAINEL, antigo)
        return antigo["aviso"]
    chars = {}
    for c, p in abas.items():
        if p.js(VIDA).get("luta"):
            chars[c] = antigo.get("chars", {}).get(c, {"itens": [], "conjuntos": []})
            chars[c]["aviso"] = "em luta: última leitura"
            continue
        vistos, itens = set(), []
        for item in _itens(inv.ler_equipados_completo(p), True) + _itens(inv.ler_bolsa_completa(p), False):
            if item["nome"].lower() not in vistos:
                vistos.add(item["nome"].lower())
                itens.append(item)
        raros.salvar_icones(p, {i["nome"].lower() for i in itens})       # figura do que ainda não tem
        chars[c] = {"itens": itens, "conjuntos": cofre.nomes(p), "atual": k.em_uso(p)}
    arquivo_seguro.gravar(PAINEL, {"gerado": time.strftime("%d/%m %H:%M"), "chars": chars, "aviso": ""})
    return "ok"


def builder(c: str) -> str:
    from bosses import k
    p = telas().get(c)
    if not p:
        return f"não achei a tela do {c}"
    p.js(f"(() => {{ const s = {k.SELETOR}; s.value = 'builder'; s.dispatchEvent(new Event('change', {{bubbles: true}})); }})()")
    return "ok"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(builder(sys.argv[2]) if sys.argv[1] == "builder" else painel())
    except Exception as erro:
        print(f"não deu: {erro}")
        sys.exit(1)
