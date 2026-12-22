"""Persistência de imbuements recusados por item e suporte completo a proteções elementais."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

import arquivo_seguro

ARQUIVO_RECUSADOS = Path(__file__).resolve().parent.parent / "conhecimento" / "imbuements_recusados.json"
CONFIG_ARQ = Path(__file__).resolve().parent.parent / "config.json"

LINHAS_OFENSIVAS: frozenset[str] = frozenset({"Strike", "Vampirism", "Void"})
LINHAS_PROTECAO: frozenset[str] = frozenset({
    "Quara Scale",
    "Dragon Hide",
    "Snake Skin",
    "Cloud Fabric",
    "Lich Shroud",
    "Demon Presence",
})
TODAS_LINHAS: frozenset[str] = LINHAS_OFENSIVAS | LINHAS_PROTECAO


def _chave_item(item: str | None) -> str:
    return (item or "*").strip().lower() or "*"


def ler_recusados(caminho: Path = ARQUIVO_RECUSADOS) -> dict[str, list[str]]:
    dados = arquivo_seguro.ler(caminho, {})
    return dados if isinstance(dados, dict) else {}


def registrar_recusa(char: str, item: str | None, linha: str, caminho: Path = ARQUIVO_RECUSADOS) -> None:
    """Registra que (char, item) não aceita 'linha'; persiste em disco para não repetir tentativas."""
    dados = ler_recusados(caminho)
    chave = f"{char}:{_chave_item(item)}"
    atuais = set(dados.get(chave, []))
    if linha not in atuais:
        dados[chave] = sorted(atuais | {linha})
        arquivo_seguro.gravar(caminho, dados)


def limpar_recusa(char: str, item: str | None, linha: str, caminho: Path = ARQUIVO_RECUSADOS) -> None:
    dados = ler_recusados(caminho)
    chave = f"{char}:{_chave_item(item)}"
    if chave in dados and linha in dados[chave]:
        restantes = [x for x in dados[chave] if x != linha]
        if restantes:
            dados[chave] = restantes
        else:
            del dados[chave]
        arquivo_seguro.gravar(caminho, dados)


def esta_recusado(
    char: str,
    item: str | None,
    linha: str,
    recusados_sessao: set[tuple[str, str]] | None = None,
    caminho: Path = ARQUIVO_RECUSADOS,
) -> bool:
    if recusados_sessao and (char, linha) in recusados_sessao and item is None:
        return True
    dados = ler_recusados(caminho)
    especifico = dados.get(f"{char}:{_chave_item(item)}", [])
    if linha in especifico:
        return True
    if recusados_sessao and (char, linha) in recusados_sessao:
        return True
    return False


def filtrar_plano(
    char: str,
    plano: Iterable[Sequence[str]],
    arma: str | None,
    recusados_sessao: set[tuple[str, str]] | None = None,
    caminho: Path = ARQUIVO_RECUSADOS,
) -> list[tuple[str, str]]:
    """Remove apenas linhas já recusadas para o item correspondente."""
    saida: list[tuple[str, str]] = []
    for passo in plano:
        slot, linha = passo[0], passo[1]
        item_ref = arma if slot.startswith("weapon") else slot.split("#")[0]
        if not esta_recusado(char, item_ref, linha, recusados_sessao, caminho):
            saida.append((slot, linha))
    return saida


def faltando_no_painel(
    painel: Sequence[Mapping[str, Any]] | None,
    plano: Sequence[Sequence[str]],
    arma: str | None,
    niveis: Mapping[str, str] | None = None,
) -> list[str] | None:
    """Devolve linhas do plano que não aparecem ativas no painel de imbuements. None = painel ilegível."""
    if not painel:
        return None
    faltas: list[str] = []
    for slot, linha in plano:
        if slot.startswith("weapon") and arma:
            itens = [i for i in painel if str(i.get("item", "")).lower() == arma.lower()]
        else:
            itens = list(painel)
        nivel = (niveis or {}).get(linha, "Powerful")
        ordem = ("Basic", "Intricate", "Powerful")
        servem = ordem[ordem.index(nivel):] if nivel in ordem else (nivel,)     # nível maior também serve
        if itens and not any(f"{n} {linha}" in str(s) for n in servem for i in itens for s in i.get("slots", [])):
            faltas.append(linha)
    return faltas


def _carregar_cfg(cfg: Mapping[str, Any] | None) -> Mapping[str, Any]:
    if cfg is not None:
        return cfg
    lido = arquivo_seguro.ler(CONFIG_ARQ, {})
    return lido if isinstance(lido, dict) else {}


def protecoes_ignoradas(cfg: Mapping[str, Any] | None = None) -> set[str]:
    """Linhas de proteção elemental ignoradas pelo custo (ex.: {'Dragon Hide'})."""
    imbu_cfg = _carregar_cfg(cfg).get("imbuements")
    if not isinstance(imbu_cfg, Mapping):
        return set()
    bruto = imbu_cfg.get("protecoes_ignoradas")
    if not isinstance(bruto, list):
        return set()
    canon = {x.lower(): x for x in TODAS_LINHAS}
    saida: set[str] = set()
    for item in bruto:
        if isinstance(item, str) and item.strip():
            nome = canon.get(item.strip().lower(), item.strip())
            saida.add(nome)
    return saida


def limites_protecao(cfg: Mapping[str, Any] | None = None) -> tuple[int, int]:
    """Devolve (teto_imbuement_protecao, teto_material_protecao) em gp."""
    imbu_cfg = _carregar_cfg(cfg).get("imbuements")
    if not isinstance(imbu_cfg, Mapping):
        return 1_000_000, 500_000
    teto_total = int(imbu_cfg.get("teto_imbuement_protecao", 1_000_000))
    teto_material = int(imbu_cfg.get("teto_material_protecao", 500_000))
    return teto_total, teto_material
