"""Junta o que o bot sabe de cada boss num só arquivo para a janela "Bosses" do Hub (conhecimento/bosses_painel.json).

Só lê arquivos; não mexe no jogo. A escolha do dono fica em conhecimento/bosses_escolha.json:
  {"pular": [bosses que o bot NÃO faz], "novos": [bosses liberados que ainda não estão na lista do bot],
   "sem_fraqueza": [entra mesmo sem monstro anotado: plano neutro]}
"""
import csv
import json
import re
import time
from pathlib import Path

AQUI = Path(__file__).parent
CON = AQUI / "conhecimento"
ELEMENTOS = ("Físico", "Fogo", "Terra", "Energia", "Gelo", "Sagrado", "Morte")


def _json(caminho, vazio):
    try:
        return json.loads(Path(caminho).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return vazio


def escolha():
    e = _json(CON / "bosses_escolha.json", {})
    return {k: list(e.get(k, [])) for k in ("pular", "novos", "sem_fraqueza")}


def lista_de_bosses():
    from fraquezas import BOSSES
    return list(BOSSES) + [n for n in escolha()["novos"] if n not in BOSSES]


def _numero(t):
    t = re.sub(r"[^\d]", "", t or "")
    return int(t) if t else None


def precos_do_csv():
    saida = {}
    try:
        for linha in csv.reader(open(AQUI / "precos.csv", encoding="utf-8"), delimiter=";"):
            if len(linha) >= 3 and _numero(linha[2]) is not None:
                saida[linha[1].strip().lower()] = _numero(linha[2])
    except OSError:
        pass
    return saida


def drops_vistos():
    """boss -> item -> {qtd, preco, destino, quando}, do drops.md (o que o bot já viu cair)."""
    por_boss = {}
    try:
        linhas = (AQUI / "drops.md").read_text(encoding="utf-8").splitlines()
    except OSError:
        return por_boss
    for l in linhas:
        c = [x.strip() for x in l.strip().strip("|").split("|")]
        if len(c) < 7 or c[0] in ("Quando", "---") or c[0].startswith("-"):
            continue
        quando, _, item, qtd, valor, origem, destino = c[:7]
        if origem.lower() in ("boss", "boss de hoje", "caçada", "cacada", ""):
            continue
        d = por_boss.setdefault(origem, {}).setdefault(item, {"qtd": 0, "preco": None, "destino": destino, "quando": quando})
        d["qtd"] += _numero(qtd) or 1
        if _numero(valor):
            d["preco"] = _numero(valor)
        d["destino"], d["quando"] = destino, quando
    return por_boss


def resistencias(boss, dados):
    caminho = dados["bosses"].get(boss, [])
    conhecidos = [m for m in caminho if m in dados["monstros"]]
    reais = [m for m in conhecidos if not m.startswith("mapa de ")]
    bichos = [dados["monstros"][m] for m in (reais or conhecidos)]
    media = {e: round(sum(b.get(e, 100) for b in bichos) / len(bichos)) if bichos else None for e in ELEMENTOS}
    medidos = dados.get("medidos", {}).get(boss, {})
    return {**media, **{k: round(v) for k, v in medidos.items() if k in ELEMENTOS}}, bool(medidos), caminho, bool(bichos)


def montar():
    dados = _json(AQUI / "bosses.json", {"bosses": {}, "monstros": {}})
    cfg = _json(AQUI / "config.json", {})
    esc = escolha()
    mortes = _json(CON / "bosses_mortes.json", {})
    vistos = drops_vistos()
    csv_precos = precos_do_csv()
    pular = set(cfg.get("bosses_pular", [])) | set(esc["pular"])
    saida = []
    for nome in lista_de_bosses():
        res, medido, caminho, tem_monstro = resistencias(nome, dados)
        validos = {k: v for k, v in res.items() if v is not None}
        drops = []
        for item, d in sorted(vistos.get(nome, {}).items(), key=lambda x: -(x[1]["preco"] or 0)):
            drops.append({"item": item, "qtd": d["qtd"], "preco": d["preco"] or csv_precos.get(item.lower()),
                          "destino": d["destino"], "quando": d["quando"]})
        saida.append({
            "nome": nome, "ir": nome not in pular, "novo": nome in esc["novos"] and nome not in dados["bosses"],
            "monstros": caminho, "tem_monstro": tem_monstro, "medido": medido, "res": res,
            "melhor": max(validos, key=validos.get) if validos else None,
            "pior": min(validos, key=validos.get) if validos else None,
            "sem_fraqueza": nome in cfg.get("bosses_sem_fraqueza", []) or nome in esc["sem_fraqueza"],
            "perigoso": nome in cfg.get("bosses_dano_alto", []), "por_ultimo": nome in cfg.get("bosses_por_ultimo", []),
            "morreu_hoje": nome in mortes.get("bosses", []), "drops": drops,
        })
    arquivo = CON / "bosses_painel.json"
    arquivo.write_text(json.dumps({"gerado": time.strftime("%d/%m %H:%M"), "bosses": saida}, ensure_ascii=False, indent=1), encoding="utf-8")
    return saida


if __name__ == "__main__":
    r = montar()
    print(len(r), "bosses")
