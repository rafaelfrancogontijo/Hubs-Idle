"""O que o bot usa em cada boss e caçada, tirado do banco de resistências. Só lê: não toca no jogo.

  python melhor.py          grava conhecimento/melhor_painel.json (usado pelo botão "Melhor equipamento")
"""
import json
import sys
from pathlib import Path

import arquivo_seguro
import bosses
import bosses_painel
import fraquezas
import perfil

AQUI = Path(__file__).parent
SAIDA = AQUI / "conhecimento" / "melhor_painel.json"
ELEMENTOS = ("Físico", "Fogo", "Terra", "Energia", "Gelo", "Sagrado", "Morte")


def linha(nome, tipo, res, pl, conjuntos):
    chars = {}
    for c in bosses.CHARS:
        chars[c] = {"arma": pl["armas"].get(c, ""), "conjunto": conjuntos.get(c, ""), "magias": pl["barras"].get(c, [])}
    return {"nome": nome, "tipo": tipo, "res": {e: 5 * round(res.get(e, 100) / 5) for e in ELEMENTOS}, "chars": chars}


def painel():
    itens = []
    for boss in fraquezas.BOSSES:
        if not bosses.conhecidas(boss):
            continue
        res, pl = bosses.resistencias(boss), bosses.plano(boss)
        conjuntos = {}
        for c in bosses.CHARS:
            venceu = bosses.receita(boss, c)
            conjuntos[c] = venceu[1] if venceu else bosses.nome_do_conjunto(c, pl["barras"][c]) if c in pl["barras"] else "Bosses"
        fichas = arquivo_seguro.ler(AQUI / "conhecimento" / "monstros.json", {})
        itens.append({**linha(boss, "boss", res, pl, conjuntos), "figura": bosses_painel.figura(boss, fichas)})
    catalogo = arquivo_seguro.ler(AQUI / "conhecimento" / "catalogo.json", {})
    for local in catalogo:
        p, _ = perfil.propor(local, [])
        if p:
            fichas = arquivo_seguro.ler(AQUI / "conhecimento" / "monstros.json", {})
            desenho = next((f for f in (bosses_painel.figura(m, fichas) for m in p["monstros"]) if f), "")
            itens.append({**linha(local, "caçada", p["recebem"], bosses.plano(None, p["recebem"]), p["conjuntos"]), "figura": desenho})
    cfg = arquivo_seguro.ler(AQUI / "config.json", {})
    return {"atual": cfg.get("hunt", {}).get("local", ""), "itens": itens}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    dados = painel()
    SAIDA.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    print(len(dados["itens"]), "linhas")
