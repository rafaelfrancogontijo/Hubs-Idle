"""Botão Otimizar (janela Melhor equipamento): arma e magias de cada char DESTA party para uma caçada ou boss,
só com o que ele tem na Bolsa e tem liberado no jogo.

  python otimizar.py ler "Quirefang Surface"       lê e grava conhecimento/otimo.json (não muda nada)
  python otimizar.py aplicar "Quirefang Surface"   cria o conjunto, organiza os ataques, veste a arma
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import figuras_jogo
import magias_jogo
from pathlib import Path

os.environ.setdefault("HUNTERA_PORTA", "9223")        # as telas são as do Hub

import arquivo_seguro                                   # noqa: E402

AQUI = Path(__file__).resolve().parent
CON = AQUI / "conhecimento"
SAIDA = CON / "otimo.json"
# dano médio de partida dos golpes do knight (físico); o dano medido pelo bot, quando houver, vale mais
EK = {"Annihilation": 2000, "Fierce Berserk": 1400, "Front Sweep": 1300, "Executioner's Throw": 1200, "Berserk": 600,
      "Groundshaker": 520, "Brutal Strike": 520, "Lesser Front Sweep": 60, "Whirlwind Throw": 310}
EK_AREA = {"Fierce Berserk", "Front Sweep", "Executioner's Throw", "Berserk", "Groundshaker", "Lesser Front Sweep"}
TIPOS = {"axe": r"axe|chopper|scythe|cleaver|halberd", "club": r"club|mace|hammer|cudgel|staff|flail",
         "sword": r"sword|blade|rapier|sabre|slayer|katana|razor"}
LIVRES = r"""[...document.querySelectorAll('.action-choice')].filter(e => !(e.disabled || e.classList.contains('disabled') || e.classList.contains('locked')))
  .map(e => [e.querySelector('.action-choice-name')?.innerText.trim(), +((e.innerText.match(/·\s*(\d+)s/) || [])[1] || 2)]).filter(a => a[0])"""


def magias_livres(p, char: str = "") -> dict[str, int]:
    """O que o jogo deixa este char usar (abre o editor, olha e fecha sem salvar)."""
    import conjunto as k
    usado = k.em_uso(p)
    k.fechar(p)
    k.abrir(p, usado)
    casas = k.grade(p) or []
    if not casas:
        return {}
    n = next((i for i, t in enumerate(casas) if t == "Definir ação"), len(casas) - 1)
    k.abrir_slot(p, n)
    p.js("[...document.querySelectorAll('.action-tabs button, .action-tabs [role=tab]')].find(b => b.innerText.trim() === 'Magias')?.click()")
    time.sleep(1)
    livres = dict(p.js(LIVRES) or [])                 # nome -> recarga em segundos
    magias_jogo.colher(p, char, livres)
    if livres and char:                                       # a runa que preenche os intervalos fica em outra aba
        p.js("[...document.querySelectorAll('.action-tabs button, .action-tabs [role=tab]')].find(b => b.innerText.trim() === 'Runas')?.click()")
        time.sleep(0.6)
        magias_jogo.colher(p, char, ["Sudden Death Rune"])
    p.js("document.querySelector('.action-close')?.click()")
    time.sleep(0.5)
    k.fechar(p)
    return livres


DIVIDEM = (("Terra Burst", "Ice Burst"),)              # recarga compartilhada (magias.md)


def saem(fila: list[str], recargas: dict, segundos: int = 120) -> set[str]:
    """Quais chegam a sair: a cada 2 s (recarga comum) vai a primeira da fila que já recarregou."""
    pronta, usadas = dict.fromkeys(fila, 0), set()
    for t in range(0, segundos, 2):
        n = next((x for x in fila if pronta[x] <= t), None)
        if n:
            usadas.add(n)
            pronta[n] = t + recargas.get(n, 2)
            for par in DIVIDEM:
                if n in par:
                    pronta.update({x: pronta[n] for x in par if x in pronta})
    return usadas


def k_grade(p) -> list[str]:
    import conjunto as k
    usado = k.em_uso(p)
    k.fechar(p)
    k.abrir(p, usado)
    casas = [t.replace(" (desligada)", "") for t in k.grade(p) or []]
    k.fechar(p)
    return casas


def podar(fila: list[str], recargas: dict) -> list[str]:
    """Fora o que nunca chega a sair (simulador/rotacao.py): ocupa casa e engana."""
    usadas = saem(fila, recargas)
    return [n for n in fila if n in usadas]


def ordenar_magias(c: str, livres: dict, res: dict, boss: bool) -> list[str]:
    """Na caçada a área vem primeiro; no boss, o golpe mais forte."""
    import bosses
    import dano_medido
    if c == "EK":
        dano = {n: dano_medido.dano("EK", n, v) * res.get("Físico", 100) / 100 for n, v in EK.items() if n in livres}
        area = EK_AREA
    else:
        dano = {n: dano_medido.dano(c, n, v) * res.get(e, 100) / 100 for n, v, e in bosses.MAGIAS[c]
                if n in livres and res.get(e, 100) > 35}
        area = {n for n in dano if not re.search(r"Strike|Spear|Sudden Death|Missile|Grenade", n)}
    forte = sorted(dano, key=dano.get, reverse=True)
    um = [n for n in forte if n not in area][:3]         # golpe de um alvo sempre vai: finaliza para mudar de box
    grandes = [n for n in forte if n in area]
    if boss:
        fila = sorted(um + grandes, key=dano.get, reverse=True)
    else:       # os dois maiores de área, depois os de um alvo (antes das áreas fracas, para saírem de verdade)
        fila = grandes[:2] + um + grandes[2:]
    if c != "EK":
        return podar(fila[:8], livres)
    # Lesser Front Sweep é área fraca (41–75): fora. Whirlwind fica no fim por ser a distância (o simulador não mede alcance)
    fila = podar([n for n in fila if n not in ("Lesser Front Sweep", "Whirlwind Throw")], livres)
    return fila[:7] + (["Whirlwind Throw"] if "Whirlwind Throw" in livres else [])


def melhor_arma(c: str, itens: list, res: dict, magias: list[str]) -> str:
    import bosses
    armas = [i for i in itens if i["categoria"] == "Arma"]
    if c == "EK":
        tipo = TIPOS.get(bosses.tipo_arma_ek(), TIPOS["sword"])
        armas = [i for i in armas if not re.search(r"bow|wand|rod", i["nome"], re.I)]
        armas = [i for i in armas if re.search(tipo, i["nome"], re.I)] or armas
        # espada elemental: o número do ataque não conta a história; vale o dano medido vezes a fraqueza
        tem = {i["nome"].lower(): i["nome"] for i in armas}
        espadas = {n: v for n, v in bosses.ESPADAS.items() if n in tem}
        if espadas:
            import adaptar
            escolhida = adaptar.arma_ek({e: (pct, 99) for e, pct in res.items()}, espadas, "")
            if escolhida in tem:
                return tem[escolhida]
    elif c == "RP":
        armas = [i for i in armas if re.search(r"bow|spear|star", i["nome"], re.I)]

    def nota(i):
        achou = re.search(r"Ataque:\s*\+?(\d+)", i["texto"])
        ataque = int(achou.group(1)) if achou else 1
        if c in ("ED", "MS"):
            elem = bosses.arquivo_seguro.ler(CON / "armas.json", {}).get(i["nome"].lower(), "")
            usados = [e for n, _, e in bosses.MAGIAS[c] if n in magias]
            return (usados.count(elem), res.get(elem, 0), ataque, i["vestido"])
        elem = {"winterblade": "Gelo", "gnome sword": "Energia", "summerblade": "Fogo"}.get(i["nome"].lower(), "Físico")
        return (0, ataque * res.get(elem, 100) / 100, ataque, i["vestido"])
    return max(armas, key=nota)["nome"] if armas else ""


def alvo_de(nome: str):
    """(resistências, é boss) pelo mesmo banco da janela."""
    painel = arquivo_seguro.ler(CON / "melhor_painel.json", {})
    linha = next((x for x in painel.get("itens", []) if x["nome"] == nome), None)
    if not linha:
        raise RuntimeError(f"não conheço {nome}")
    return linha["res"], linha["tipo"] == "boss"


def ler(nome: str) -> dict:
    import manual
    from explorar import contas
    res, boss = alvo_de(nome)
    try:                                                  # o que está vestido agora, para a arma em uso na janela
        import ler_equipado
        ler_equipado.main()
    except Exception as erro:
        print(f"equipamento: {erro}", file=sys.stderr)
    aviso = manual.painel()
    painel = arquivo_seguro.ler(manual.PAINEL, {}).get("chars", {})
    tudo = arquivo_seguro.ler(SAIDA, {})
    saida = {}
    for c, p in contas(False).items():
        itens = painel.get(c, {}).get("itens", [])
        livres = magias_livres(p, c)
        na_barra = k_grade(p)
        magias = ordenar_magias(c, livres, res, boss)
        if c in ("RP", "ED", "MS") and "Sudden Death Rune" in na_barra:
            magias = podar(magias + ["Sudden Death Rune"], livres)   # preenche os intervalos, se sobrar algum
        tambem = outros_ataques(c, na_barra, magias)
        if tambem:
            runas(p, c, tambem)
        saida[c] = {"arma": melhor_arma(c, itens, res, magias), "magias": magias, "tambem": tambem,
                    "conjunto": ("OT " + nome)[:20].strip(), "aviso": "" if aviso == "ok" else aviso, "feito": False}
    tudo[nome] = {"hora": time.strftime("%d/%m %H:%M"), "chars": saida}
    arquivo_seguro.gravar(SAIDA, tudo)
    return saida


def outros_ataques(c: str, na_barra: list, magias: list) -> list[str]:
    """Runas e lanças que já estão na barra: o Otimizar não mexe nelas, mas fazem parte da rotação."""
    import bosses
    filler = {n for n, _, _ in bosses.FILLER.get(c, [])}
    achados = [n for n in na_barra if n in filler or (n.endswith(" Rune") and "Healing" not in n)]
    return [n for n in dict.fromkeys(achados) if n not in magias]


def runas(p, c: str, nomes: list) -> None:
    """Texto e símbolo das runas (outra aba da lista do editor)."""
    import conjunto as k
    usado = k.em_uso(p)
    k.fechar(p)
    k.abrir(p, usado)
    casas = k.grade(p) or []
    if casas:
        k.abrir_slot(p, next((i for i, t in enumerate(casas) if t == "Definir ação"), len(casas) - 1))
        p.js("[...document.querySelectorAll('.action-tabs button, .action-tabs [role=tab]')].find(b => b.innerText.trim() === 'Runas')?.click()")
        time.sleep(0.6)
        magias_jogo.colher(p, c, nomes)
        try:                                              # a runa é um item: o desenho dela vem dos itens do jogo
            figuras_jogo.gerar([n for n in nomes if n.endswith(" Rune")])
        except Exception as erro:
            print(f"figuras: {erro}", file=sys.stderr)
        p.js("document.querySelector('.action-close')?.click()")
        time.sleep(0.5)
    k.fechar(p)


def todos(c: str) -> list[str]:
    """Tudo o que conta como ataque para a classe: o que não entra na lista nova sai da barra."""
    import bosses
    return list(EK) if c == "EK" else [n for n, _, _ in bosses.MAGIAS[c]] + ["Sudden Death Rune"]


def montar_pelo_codigo(p, c: str, novo: str, magias: list[str]) -> bool:
    """O conjunto em uso, com os ataques trocados, importado de uma vez pelo código do jogo e ligado."""
    import codigo_barra
    import cofre
    import conjunto as k
    try:
        atual = cofre.copiar(p)
        if not atual:
            return False
        pronto = codigo_barra.trocar_ataques(atual, magias, todos(c))
        if not cofre.importar(p, novo, pronto):
            return False
        if k.em_uso(p) == novo:                            # já vestido: troca e volta para carregar o importado
            outro = next((n for n in k.opcoes(p) if n != novo), None)
            if not outro or not k.usar(p, outro):
                return False
        if not k.usar(p, novo):
            return False
        time.sleep(1)
        return codigo_barra.ler(cofre.copiar(p))[1] == codigo_barra.ler(pronto)[1]
    except Exception as erro:
        print(f"{c}: código: {erro}", file=sys.stderr)
        return False


def aplicar(nome: str) -> str:
    import bosses
    import cofre
    import conjunto as k
    import manual
    from explorar import contas
    escolhido = ler(nome)

    class B:                                              # o que bosses.montar precisa
        abas = contas(False)
        log = staticmethod(print)

    recados = []
    for c, d in escolhido.items():
        p = B.abas[c]
        if p.js(bosses.VIDA).get("luta"):
            recados.append(f"{c}: em luta de boss, não mexi")
            continue
        if not d["magias"]:
            recados.append(f"{c}: não li as magias")
            continue
        novo = d["conjunto"]
        if not montar_pelo_codigo(p, c, novo, d["magias"]):
            # sem código (o jogo mudou o formato ou não deixou importar): casa por casa, como antes
            if novo not in k.opcoes(p) and not k.salvar_como(p, novo):
                recados.append(f"{c}: o jogo não deixou criar o conjunto (lista cheia?)")
                continue
            bosses.ATAQUES |= set(d["magias"]) | set(todos(c))   # o que sai da lista também tem de sair da barra
            if not bosses.montar(B, c, novo, d["magias"]):
                recados.append(f"{c}: o conjunto ficou diferente do planejado")
            if not k.usar(p, novo):
                recados.append(f"{c}: não consegui ligar o conjunto")
                continue
        cofre.anotar_codigo(p, c, novo)
        arma = d["arma"]
        if arma:
            p.js(bosses.EQUIPAR % json.dumps(arma.lower()))
            time.sleep(1.5)
            if not bosses.inv_motor.esta_equipado(p, arma.lower()):
                recados.append(f"{c}: não consegui vestir {arma}")
        with arquivo_seguro.travado(manual.ARQUIVO):      # o bot passa a respeitar esta escolha nesta caçada
            m = arquivo_seguro.ler(manual.ARQUIVO, {})
            m.setdefault(nome, {})[c] = {"itens": [arma] if arma else [], "conjunto": novo}
            arquivo_seguro.gravar(manual.ARQUIVO, m)
        d["feito"] = True
    tudo = arquivo_seguro.ler(SAIDA, {})
    tudo[nome]["chars"] = escolhido
    tudo[nome]["recados"] = recados
    arquivo_seguro.gravar(SAIDA, tudo)
    return "; ".join(recados) or "ok"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from ler_bestiario import ocupado
    try:
        if ocupado():
            print("O bot está num boss ou se preparando na cidade: tente daqui a pouco.", file=sys.stderr)
            sys.exit(2)
        print(ler(sys.argv[2]) if sys.argv[1] == "ler" else aplicar(sys.argv[2]))
    except Exception as erro:
        texto = str(erro)
        if "Uncaught" in texto or "navigat" in texto:
            texto = "a tela de um personagem estava recarregando. Clique em Ler de novo."
        print(texto, file=sys.stderr)
        sys.exit(1)
