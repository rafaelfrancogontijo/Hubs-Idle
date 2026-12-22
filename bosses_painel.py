"""Junta o que o bot sabe de cada boss num só arquivo para a janela "Bosses" do Hub (conhecimento/bosses_painel.json).

Só lê arquivos; não mexe no jogo. A escolha do dono fica em conhecimento/bosses_escolha.json:
  {"pular": [bosses que o bot NÃO faz], "novos": [bosses liberados que ainda não estão na lista do bot],
   "sem_fraqueza": [entra mesmo sem monstro anotado: plano neutro]}
"""
import base64
import csv
import json
import re
import time
from pathlib import Path

import lutas
from painel import icone_de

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
    return {k: list(e.get(k, [])) for k in ("pular", "novos", "sem_fraqueza", "perigosos", "tranquilos", "testar")}


def lista_de_bosses():
    """Os que o bot já sabe fazer primeiro; depois o resto dos bosses do jogo (dono, 22/12: ver todos)."""
    from fraquezas import BOSSES
    conhecidos = list(BOSSES) + [n for n in escolha()["novos"] if n not in BOSSES]
    todos = conhecidos + sorted(n for n in _json(CON / "bosses_jogo.json", []) if n not in conhecidos)
    jogo = _json(CON / "bosses_ordem_jogo.json", [])                # a mesma ordem de Caçada > Bosses
    return sorted(todos, key=lambda n: jogo.index(n) if n in jogo else len(jogo))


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
    junto = {**media, **{k: v for k, v in medidos.items() if k in ELEMENTOS}}
    junto = {k: None if v is None else 5 * round(v / 5) for k, v in junto.items()}       # no jogo é sempre de 5 em 5
    return junto, bool(medidos), caminho, bool(bichos) or bool(medidos)


def requisitos(linhas, nivel_padrao=None):
    """Da tela do boss ("Antes de partir" ... "Acesso") para {"liberado", "faltas": [texto]}. Só o que falta aparece."""
    if "Antes de partir" not in linhas:
        return None
    i = linhas.index("Antes de partir")
    liberado = "Não liberado" not in linhas[:i]
    fim = linhas.index("Acesso", i) if "Acesso" in linhas[i:] else len(linhas)
    titulos = ("Level mínimo", "Stamina", "Entrada diária", "Abates necessários", "Derrote antes", "Chave", "Quest", "Itens necessários")
    secoes, atual = {}, None
    for l in linhas[i + 1:fim]:
        if l in titulos:
            atual = secoes.setdefault(l, [])
        elif atual is not None:
            atual.append(l)
    faltas = []
    nivel, meu = secoes.get("Level mínimo", []), None
    if len(nivel) > 1:
        meu = _numero(nivel[1])
    if nivel and meu and _numero(nivel[0]) and meu < _numero(nivel[0]):
        faltas.append(f"Level {nivel[0]} (está no {meu})")
    abates, itens = [], secoes.get("Abates necessários", [])
    for bicho, quanto in zip(itens[::2], itens[1::2]):
        partes = [_numero(x) for x in quanto.split("/")]
        if len(partes) == 2 and None not in partes and partes[0] < partes[1]:
            abates.append(f"{bicho} {quanto}")
    if abates:
        faltas.append("Bestiário, falta matar: " + ", ".join(abates))
    antes, itens = [], secoes.get("Derrote antes", [])
    for n, l in enumerate(itens):
        if l != "✓" and "✓" not in l and itens[n + 1:n + 2] != ["✓"]:
            antes.append(l)
    if antes:
        faltas.append("Derrotar antes: " + ", ".join(antes))
    chave = " ".join(secoes.get("Chave", []))
    if chave and not liberado and "aberta pra você" not in chave:
        faltas.append("Chave: " + chave)
    for t in ("Quest", "Itens necessários"):
        if secoes.get(t) and not liberado:
            faltas.append(f"{t}: " + " ".join(secoes[t]))
    return {"liberado": liberado, "faltas": faltas if not liberado else []}


def acesso_dos_chars(lidos, nome):
    """{char: requisitos}. Quem só difere em alguns abates fica com o mesmo texto, para a janela juntar numa linha."""
    saida, visto = {}, {}
    for c in ("EK", "RP", "ED", "MS"):
        r = requisitos(lidos.get(c, {}).get(nome, []))
        if not r:
            continue
        forma = tuple(re.sub(r"[\d.]+ / ", "", f) for f in r["faltas"])
        r["faltas"] = visto.setdefault(forma, r["faltas"])
        saida[c] = r
    return saida


def figura(nome, fichas):
    """Caminho do desenho do bicho: o animado, se o bot já gravou; senão o parado do Bestiary; senão ""."""
    animado = lutas.ANIMADAS / f"{lutas.slug(nome)}.gif"
    if animado.exists():
        return str(animado)
    parado = lutas.ANIMADAS / f"parado_{lutas.slug(nome)}.png"
    if not parado.exists() and len(fichas.get(nome, {}).get("figura") or "") > 800:
        parado.parent.mkdir(parents=True, exist_ok=True)
        parado.write_bytes(base64.b64decode(fichas[nome]["figura"]))
    return str(parado) if parado.exists() else ""


def figura_item(nome):
    for caminho in (CON / "icones_anim" / (icone_de(nome).stem + ".gif"), icone_de(nome)):
        if caminho.exists():
            return str(caminho)
    return ""


def loot_do_boss(boss, loot, stats, precos, vistos):
    """Loot que o jogo mostra (mais o que já caiu), com preço e chance medida."""
    nomes = {i["nome"].lower(): i.get("raridade", "") for i in loot.get("bosses", {}).get(boss, [])}
    for nome in list(stats.get(boss, {}).get("itens", {})) + list(vistos.get(boss, {})):
        nomes.setdefault(nome.lower(), "")
    saida = []
    for nome, raridade in nomes.items():
        vezes, saques, pct = lutas.chance(stats, boss, nome)
        preco = (precos.get(nome, {}).get("preco") or vistos.get(boss, {}).get(nome, {}).get("preco")
                 or precos_do_csv().get(nome))
        saida.append({"nome": nome, "raridade": raridade, "figura": figura_item(nome), "preco": preco,
                      "vezes": vezes, "saques": saques, "pct": pct,
                      "vistos": vistos.get(boss, {}).get(nome, {}).get("qtd", 0)})
    return saida


def montar():
    dados = _json(AQUI / "bosses.json", {"bosses": {}, "monstros": {}})
    cfg = _json(AQUI / "config.json", {})
    esc = escolha()
    mortes = _json(CON / "bosses_mortes.json", {})
    vistos = drops_vistos()
    csv_precos = precos_do_csv()
    fichas = _json(CON / "monstros.json", {})
    stats, loot, estrelas, precos = (_json(a, {}) for a in (lutas.LUTAS, lutas.LOOT, lutas.ESTRELAS, lutas.PRECOS))
    pular = set(cfg.get("bosses_pular", [])) | set(esc["pular"])
    from fraquezas import BOSSES
    from motor.defesa import BOSSES_ALTO_RISCO_PADRAO
    import morte
    de_fabrica = set(cfg.get("bosses_dano_alto", [])) | set(BOSSES_ALTO_RISCO_PADRAO)
    lidos = _json(CON / "bosses_requisitos.json", {})
    import resist
    testes = _json(CON / "teste_elementos.json", {}).get("bosses", {})
    for nome, t in testes.items():
        caminho_do_boss = dados["bosses"].setdefault(nome, [])
        caminho_do_boss += [m for m in resist.vistos(t.get("golpes", []), nome, dados["monstros"]) if m not in caminho_do_boss]
    saida = []
    for nome in lista_de_bosses():
        res, medido, caminho, tem_monstro = resistencias(nome, dados)
        validos = {k: v for k, v in res.items() if v is not None}
        palpite = bool(caminho) and all(m.startswith("mapa de ") for m in caminho)
        caminho = [m for m in caminho if not m.startswith("mapa de ")]      # "mapa de ..." não é monstro: nunca aparece
        if palpite and not medido and set(validos.values()) <= {100}:       # tudo 100% sem monstro lido = não sabemos
            res, validos, tem_monstro = dict.fromkeys(res), {}, False
        drops = []
        for item, d in sorted(vistos.get(nome, {}).items(), key=lambda x: -(x[1]["preco"] or 0)):
            drops.append({"item": item, "qtd": d["qtd"], "preco": d["preco"] or csv_precos.get(item.lower()),
                          "destino": d["destino"], "quando": d["quando"]})
        fora = nome not in BOSSES and nome not in esc["novos"]        # só existe no jogo: o bot não faz até marcar
        ficha = morte.protecao_recomendada(nome) or {}
        sugerido = nome in de_fabrica or bool(ficha.get("hitkill"))
        motivo = ""
        if ficha.get("hitkill"):
            golpe = ficha.get("combo_letal") or ficha.get("maior_golpe")
            motivo = f"Sugerido porque já morreram nele ({ficha.get('mortes', 1)}x, última {ficha.get('ultima', '?')}" + (f", {golpe} de dano" if golpe else "") + ")."
        elif sugerido:
            motivo = "Sugerido porque está na lista de bosses de dano alto."
        saida.append({
            "liberadas": lutas.liberadas_de(estrelas, nome, ("EK", "RP", "ED", "MS")), "catalogo": fora,
            "acesso": acesso_dos_chars(lidos, nome), "perigoso_sugerido": sugerido, "perigoso_motivo": motivo,
            "nome": nome, "ir": not fora and nome not in pular, "novo": nome in esc["novos"] and nome not in dados["bosses"],
            "monstros": caminho, "tem_monstro": tem_monstro, "testar": nome in esc["testar"],
            "res_monstros": {m: {**dados["monstros"].get(m, {}), **dados.get("medidos", {}).get(m, {})} for m in caminho}, "medido": medido, "res": res,
            "melhor": max(validos, key=validos.get) if validos else None,
            "pior": min(validos, key=validos.get) if validos else None,
            "sem_fraqueza": nome in cfg.get("bosses_sem_fraqueza", []) or nome in esc["sem_fraqueza"],
            "perigoso": (sugerido or nome in esc["perigosos"]) and nome not in esc["tranquilos"], "por_ultimo": nome in cfg.get("bosses_por_ultimo", []),
            "morreu_hoje": nome in mortes.get("bosses", []), "drops": drops,
            "figura": figura(nome, fichas), "figuras_monstros": {m: figura(m, fichas) for m in caminho},
            "lutas": stats.get(nome, {}).get("lutas", 0), "loot": loot_do_boss(nome, loot, stats, precos, vistos),
            "estrelas": estrelas.get("escolha", {}).get(nome, {}).get("estrelas", 0),
            "chars": estrelas.get("escolha", {}).get(nome, {}).get("chars", []),
            "opcoes": estrelas.get("opcoes", {}).get(nome, []),
        })
    arquivo = CON / "bosses_painel.json"
    arquivo.write_text(json.dumps({"gerado": time.strftime("%d/%m %H:%M"), "bosses": saida}, ensure_ascii=False, indent=1), encoding="utf-8")
    return saida


if __name__ == "__main__":
    r = montar()
    print(len(r), "bosses")
