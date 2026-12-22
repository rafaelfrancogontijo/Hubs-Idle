"""Calcula quanto o boss recebe de cada elemento pelo "Dano causado" do Analisador (ideia do dono, 22/12).

amostras = [(ação, elemento, dano médio por golpe, nº de golpes), ...]
esperado = {ação: dano médio por golpe num alvo que recebe 100%}, tirado de calibrar() numa caçada conhecida
(assim crítico, level e bônus entram dos dois lados da conta).
No jogo a resistência é sempre múltiplo de 5: o resultado é arredondado.

O detalhe do analisador dá o TOTAL e o DPS de cada ação, sem o número de golpes (capturas do dono, 22/12).
Ainda falta essa contagem: aqui só a leitura do total, o cálculo e a gravação.
"""
import json
import re
from pathlib import Path

import arquivo_seguro

ARQUIVO = Path(__file__).parent / "bosses.json"
MINIMO_GOLPES = 8       # o dano varia de um golpe para outro: com poucos golpes a conta engana
PASSO = 5


def totais(linhas):
    """{ação: dano total} das linhas do detalhe, como '1\nFierce Berserk\n22,1k (340 DPS)\n42,4%'."""
    saida = {}
    for texto in linhas:
        partes = [p.strip() for p in texto.split("\n") if p.strip()]
        nome = next((p for p in partes if not p[0].isdigit()), None)
        achado = re.search(r"([\d.,]+)\s*(kk|k)?\s*\(", texto)
        if nome and achado:
            numero, sufixo = achado.groups()
            numero = float(numero.replace(",", ".")) if sufixo else float(re.sub(r"\D", "", numero))
            saida[nome] = round(numero * {"kk": 1_000_000, "k": 1000, None: 1}[sufixo])
    return saida


def calibrar(amostras, recebem):
    """{ação: dano a 100%} a partir de golpes em monstros de resistência conhecida (recebem = {elemento: %})."""
    return {acao: dano * 100 / recebem[e] for acao, e, dano, n in amostras if recebem.get(e) and n >= MINIMO_GOLPES}


def calcular(amostras, esperado):
    """{elemento: % recebida}, pesada pelos golpes. Elemento com poucos golpes fica de fora."""
    soma, golpes = {}, {}
    for acao, e, dano, n in amostras:
        if esperado.get(acao) and n:
            soma[e] = soma.get(e, 0) + 100 * dano / esperado[acao] * n
            golpes[e] = golpes.get(e, 0) + n
    return {e: PASSO * round(soma[e] / golpes[e] / PASSO) for e in soma if golpes[e] >= MINIMO_GOLPES}


def anotados(boss, arquivo=ARQUIVO):
    return json.loads(arquivo.read_text(encoding="utf-8")).get("medidos", {}).get(boss, {})


def anotar(boss, medidas, arquivo=ARQUIVO):
    """Só acrescenta ou atualiza o que foi medido; o resto continua guardado."""
    with arquivo_seguro.travado(arquivo):
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        dados.setdefault("medidos", {}).setdefault(boss, {}).update(medidas)
        arquivo_seguro.gravar(arquivo, dados)


# ---------- teste de elementos pelo registro de Combate do jogo (dono, 22/12) ----------
# Cada linha do registro diz o alvo e o dano; a cor é o elemento. Não precisa do Analisador (premium).

CORES = {(255, 153, 0): "Fogo", (204, 51, 204): "Energia", (102, 204, 255): "Gelo", (60, 220, 60): "Terra",
         (240, 220, 60): "Sagrado", (194, 90, 90): "Morte", (225, 60, 60): "Físico", (180, 180, 180): "Físico"}
ELEMENTOS = ("Físico", "Fogo", "Terra", "Energia", "Gelo", "Sagrado", "Morte")
ACERTO = re.compile(r"^(?:Você acertou|You hit) (.+?) (?:causando|for) ([\d.,]+)\.$")
CONJURO = re.compile(r"^(?:Você conjurou|You cast) (.+?)\.$")
JUNTO_MS = 150          # os acertos de uma magia saem junto com a fala dela; o resto é ataque comum
LUTAS_DE_TESTE = 3
DEFESA_ALTA = 75        # melhor elemento abaixo disto: o bicho apanha pouco de tudo
SEM_DANO = re.compile(r"^(.+?) (?:não sofreu dano|takes no damage)\.$")
MINIMO_IMUNE = 3
ARTIGO = r"^(?:an?|um|uma) "


USOU = re.compile(r"^(?:Você usou uma|You used a) (.+? Rune)\.$")
SEM_DANO_PROPRIO = ("exura", "utamo", "utani", "utito", "utura", "exeta", "exana")     # cura e apoio: não batem
PALAVRAS = (("tera", "Terra"), ("frigo", "Gelo"), ("flam", "Fogo"), ("vis", "Energia"), ("san", "Sagrado"), ("mort", "Morte"))
RUNAS = {"Sudden Death Rune": "Morte", "Stone Shower Rune": "Terra", "Fireball Rune": "Fogo", "Great Fireball Rune": "Fogo",
         "Icicle Rune": "Gelo", "Avalanche Rune": "Gelo", "Thunderstorm Rune": "Energia"}


def elemento_da_acao(acao):
    """Pelas palavras da magia ou o nome da runa; None quando não dá para saber."""
    if acao in RUNAS:
        return RUNAS[acao]
    palavras = acao.split()
    return next((e for p, e in PALAVRAS if p in palavras), None)


def golpes(linhas, char, guardar=True, horas=None):
    """linhas = [[ms, texto, cor "rgb(r, g, b)"]] -> [(char, ação, elemento, alvo, dano)]. Críticos ficam de fora.
    No jogo o golpe é escrito ANTES da fala da magia que o causou, no mesmo instante. Dano 0 = "não sofreu dano"."""
    if guardar:
        guardar_linhas(linhas, char)
    falas = []
    for ms, texto, _ in linhas:
        fala = CONJURO.match(texto.strip()) or USOU.match(texto.strip())
        if fala and not fala.group(1).startswith(SEM_DANO_PROPRIO):
            falas.append((ms, fala.group(1)))
    saida, k = [], 0
    for ms, texto, cor in linhas:
        texto = texto.strip()
        acerto, nada = ACERTO.match(texto), SEM_DANO.match(texto)
        if not acerto and not nada:
            continue
        while k < len(falas) and falas[k][0] < ms - 20:
            k += 1
        acao = falas[k][1] if k < len(falas) and abs(falas[k][0] - ms) <= JUNTO_MS else "ataque"
        alvo = re.sub(ARTIGO, "", (acerto or nada).group(1), flags=re.I)
        if nada:
            e, dano = elemento_da_acao(acao), 0
        else:
            e, dano = CORES.get(tuple(int(v) for v in re.findall(r"\d+", cor)[:3])), int(re.sub(r"\D", "", acerto.group(2)))
            if e == "Terra" and char in ("EK", "RP"):       # golpe físico em bicho de sangue verde sai verde
                continue
        if e:
            saida.append((char, acao, e, alvo, dano))
            if horas is not None:
                horas.append(ms)
    return saida


def imunes(lista, alvos=None, minimo=3):
    """Elementos que não estão funcionando: pelo menos `minimo` "não sofreu dano" e o dobro disso que de acertos.
    alvos = nomes (minúsculos) a considerar; None = todos."""
    zeros, acertos = {}, {}
    for _, _, e, alvo, dano in lista:
        if alvos is None or alvo.lower() in alvos:
            conta = acertos if dano else zeros
            conta[e] = conta.get(e, 0) + 1
    return {e for e, n in zeros.items() if n >= minimo and n > 2 * acertos.get(e, 0)}


def guardar_linhas(linhas, char, pasta=ARQUIVO.parent / "conhecimento"):
    """Cópia crua do que o registro de Combate mostrou na última luta, para conferir a medição depois."""
    if len(linhas) < 50:
        return
    try:
        (pasta / f"teste_linhas_{char}.json").write_text(json.dumps(linhas, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


JANELA_DEFESA_MS = 20000
DEFESA_CAINDO = 2.0        # o golpe no boss fica pelo menos 2x mais forte ao longo da luta: a defesa dele muda


def nivelar(lista, horas, boss):
    """Boss cuja defesa cai durante a luta (Dread Maiden, 22/12): devolve os golpes como se ela já tivesse caído.

    dano = força do golpe x quanto a defesa deixa passar naquele momento; as duas partes saem das próprias linhas.
    Sem queda de verdade a lista volta igual. Zero (imune) continua zero."""
    idx = [i for i, g in enumerate(lista) if g[4] and g[3].lower() == boss.lower()]
    if len(idx) < 40:
        return list(lista)
    t0 = min(horas[i] for i in idx)
    janela = {i: int((horas[i] - t0) // JANELA_DEFESA_MS) for i in idx}
    chave = {i: (lista[i][0], lista[i][1], lista[i][2]) for i in idx}
    passa = {w: 1.0 for w in janela.values()}
    for _ in range(12):
        soma = {}
        for i in idx:
            s = soma.setdefault(chave[i], [0.0, 0.0])
            s[0] += lista[i][4]
            s[1] += passa[janela[i]]
        forca = {k: a / b for k, (a, b) in soma.items()}
        razoes = {}
        for i in idx:
            razoes.setdefault(janela[i], []).append(lista[i][4] / forca[chave[i]])
        passa = {w: sorted(v)[len(v) // 2] for w, v in razoes.items()}
        teto = max(passa.values())
        passa = {w: max(v / teto, 0.02) for w, v in passa.items()}
    if len(passa) < 3 or max(passa.values()) / min(passa.values()) < DEFESA_CAINDO:
        return list(lista)
    saida = list(lista)
    for i in idx:
        g = lista[i]
        saida[i] = type(g)([*g[:4], round(g[4] / passa[janela[i]])])
    return saida


def medir(lista, conhecidos, base=None):
    """(medidas, base). conhecidos = {bicho: {elemento: %}} do Bestiary; base = dano a 100% já visto em outras lutas.
    medidas = {alvo desconhecido: {elemento: % múltiplo de 5}}, só com golpes suficientes."""
    por_nome = {n.lower(): r for n, r in conhecidos.items()}
    somas = {}
    for c, acao, e, alvo, dano in lista:
        r = dano and por_nome.get(alvo.lower(), {}).get(e)
        if r:
            s = somas.setdefault(f"{c}|{acao}|{e}", [0.0, 0])
            s[0] += dano * 100 / r
            s[1] += 1
    base = {**(base or {}), **{k: s / n for k, (s, n) in somas.items() if n >= 3}}
    pontos = {}
    nulos = {}
    for c, acao, e, alvo, dano in lista:
        if alvo.lower() in por_nome:
            continue
        if not dano:
            nulos[(alvo, e)] = nulos.get((alvo, e), 0) + 1
            continue
        cheio = base.get(f"{c}|{acao}|{e}")
        if cheio:
            pontos.setdefault(alvo, {}).setdefault(e, []).append(100 * dano / cheio)
    medidas = {a: {e: PASSO * round(sum(v) / len(v) / PASSO) for e, v in els.items() if len(v) >= MINIMO_GOLPES}
               for a, els in pontos.items()}
    for (alvo, e), n in nulos.items():          # só é imune se nunca levou dano daquele elemento
        if n >= MINIMO_IMUNE and e not in pontos.get(alvo, {}):
            medidas.setdefault(alvo, {})[e] = 0
    for m in medidas.values():     # tudo baixo por igual é defesa do bicho, não elemento (Ragiaz, 22/12): vale a comparação
        teto = max(m.values(), default=0)
        if len(m) >= 3 and 0 < teto < DEFESA_ALTA:
            m.update({e: PASSO * round(v * 100 / teto / PASSO) for e, v in m.items()})
    return {a: m for a, m in medidas.items() if m}, base


def vistos(lista, boss, conhecidos):
    """Monstros do caminho que apareceram nos golpes (tudo que não é o próprio boss), com o nome como no Bestiary."""
    nomes = {n.lower(): n for n in conhecidos}
    saida = []
    for g in lista:
        alvo = g[3]
        if alvo.lower() != boss.lower() and nomes.get(alvo.lower(), alvo) not in saida:
            saida.append(nomes.get(alvo.lower(), alvo))
    return saida
