"""Adaptação durante a luta (dono, 22/12): o que o registro de Combate mostra decide elemento e arma.

As regras calculam e valem sozinhas; se houver o ajudante (adaptar_ia.py), ele pode trocar a sugestão dentro das
opções. Elemento imune nunca fica.
"""
from __future__ import annotations

import threading

import resist
try:
    import adaptar_ia                    # só na versão privada: a pública decide pelas regras
except ImportError:
    adaptar_ia = None

CORTE = 35              # o bicho recebe isto ou menos (toma 65% a menos): o elemento sai
MOMENTOS = 4            # golpes do elemento em instantes diferentes para confiar na conta
JANELA_MS = 90000       # no caminho vale o que está sendo enfrentado agora
ESPADA_FISICA = "blade of destruction"
ELEMENTO_FRACO = 60     # a espada física (sem números conhecidos) só entra se gelo, energia e fogo rendem isto ou menos
TROCA_SE_MELHOR = 1.15  # só troca de arma se a outra render 15% a mais (não fica indo e voltando)


def analisar(linhas: dict, conhecidos: dict, base: dict | None = None, boss: str | None = None) -> dict:
    """{elemento: (% que o alvo recebe, instantes)}. linhas = {char: linhas do registro}; boss = só ele e cápsulas."""
    golpes, horas = [], []
    for c, ls in linhas.items():
        if not boss and ls:
            ls = [x for x in ls if x[0] >= ls[-1][0] - JANELA_MS]
        h: list = []
        golpes += resist.golpes(ls, c, guardar=False, horas=h)
        horas += h
    if boss:
        pares = [(g, t) for g, t in zip(golpes, horas) if g[3].lower() == boss.lower() or "capsule" in g[3].lower()]
        golpes, horas = [g for g, _ in pares], [t for _, t in pares]
        golpes = resist.nivelar(golpes, horas, boss)          # defesa que cai não pode parecer elemento fraco
    medidas, _ = resist.medir(golpes, conhecidos, base)
    nomes = {n.lower(): r for n, r in conhecidos.items()}
    soma, peso, quando = {}, {}, {}
    for (c, _, e, alvo, _d), t in zip(golpes, horas):
        v = (nomes.get(alvo.lower()) or medidas.get(alvo, {})).get(e)
        if v is None:
            continue
        soma[e] = soma.get(e, 0) + v
        peso[e] = peso.get(e, 0) + 1
        quando.setdefault(e, set()).add((c, t // 500))
    return {e: (round(soma[e] / peso[e]), len(quando[e])) for e in soma}


def ruins(analise: dict) -> list:
    """Elementos que não compensam, do pior para o menos ruim."""
    return sorted((e for e, (pct, n) in analise.items() if n >= MOMENTOS and pct <= CORTE), key=lambda e: analise[e][0])


def decidir(analise: dict, prontos: dict) -> dict:
    """{char: elemento a tirar ou None}. prontos = {char: {elemento: conjunto sem ele}}."""
    fora = ruins(analise)
    return {c: next((e for e in fora if e in por_elemento), None) for c, por_elemento in prontos.items()}


def arma_ek(analise: dict, espadas: dict, atual: str) -> str:
    """A espada de melhor dano: gelo, energia, fogo ou físico. Elemento ainda não visto conta como normal."""
    pct = lambda e: analise[e][0] if e in analise and analise[e][1] >= MOMENTOS else 100
    nota = {s: dano * pct(e) / 100 * (1.1 if s == "winterblade" else 1) for s, (e, dano) in espadas.items()}
    melhor = max(nota, key=nota.get)
    visto = [pct(e) for e, _ in espadas.values() if e in analise]
    if analise.get("Físico", (0, 0))[1] >= MOMENTOS and visto and max(visto) <= ELEMENTO_FRACO \
            and pct("Físico") > max(visto) * TROCA_SE_MELHOR:
        return ESPADA_FISICA
    if atual in nota and nota[melhor] < nota[atual] * TROCA_SE_MELHOR:
        return atual
    return melhor


def aquecer() -> None:
    if adaptar_ia:
        adaptar_ia.aquecer()


class Consulta:
    """Uma pergunta por análise diferente, sem parar a vigia da luta."""

    def __init__(self):
        self.chave, self.resposta, self.linha = None, {}, None

    def escolha(self, chave, analise: dict, opcoes: dict, sugestao: dict, log=lambda t: None) -> dict:
        ocupada = self.linha is not None and self.linha.is_alive()
        if adaptar_ia and chave != self.chave and not ocupada:
            self.chave, self.resposta = chave, {}

            def rodar():
                self.resposta = adaptar_ia.perguntar_modelo(analise, opcoes, sugestao)
                log(f"modelo local: {self.resposta or 'sem resposta, vale a regra'}")

            self.linha = threading.Thread(target=rodar, daemon=True)
            self.linha.start()
        return {**sugestao, **(self.resposta if chave == self.chave else {})}
