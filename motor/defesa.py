"""Planejamento defensivo preventivo antes do combate (ZeroBot style)."""
from __future__ import annotations

import re
from typing import Any, Iterable, Mapping

from cdp import Pagina
from motor import imbuements as _imbuements
from motor.modelos import PlanoDefensivo

PROTECAO_ANEIS: tuple[str, ...] = ("might ring",)

COLAR_ELEMENTAL: dict[str, tuple[str, ...]] = {
    "Gelo": ("glacier amulet", "collar of blue plasma"),
    "Fogo": ("magma amulet", "collar of red plasma"),
    "Terra": ("terra amulet", "collar of green plasma"),
    "Energia": ("lightning pendant", "collar of blue plasma"),
    "Morte": ("necklace of the deep", "koshei's ancient amulet"),
    "Físico": ("stone skin amulet", "collar of red plasma"),
}

IMBUEMENT_PROTECAO: dict[str, str] = {
    "Gelo": "Quara Scale",
    "Fogo": "Dragon Hide",
    "Terra": "Snake Skin",
    "Energia": "Cloud Fabric",
    "Morte": "Lich Shroud",
    "Sagrado": "Demon Presence",
}

BOSSES_ALTO_RISCO_PADRAO: frozenset[str] = frozenset({
    "Plagirath",
    "Alptramun",
    "Malofur Mangrinder",
    "Zamulosh",
    "Razzagorn",
    "Mazoran",
    "The Shatterer",
})

SHIELD_HUD_JS = r"""document.querySelector('.hud-mp')?.getAttribute('title') || ''"""


def normalizar_lista(itens: Iterable[str]) -> list[str]:
    return [x.strip().lower() for x in itens if isinstance(x, str) and x.strip()]


def elemento_predominante_hunt(fichas_monstros: Mapping[str, Any] | None) -> str | None:
    """Infere elemento ofensivo provável em mapas temáticos sem depender de morte prévia."""
    if not fichas_monstros:
        return None
    nomes = " ".join(fichas_monstros.keys()).lower()
    pistas = (
        ("Gelo", ("ice", "winter", "frost", "glacier", "cold")),
        ("Fogo", ("fire", "hell", "blaze", "summer", "magma", "infer")),
        ("Energia", ("energy", "storm", "spark", "lightning", "electric")),
        ("Terra", ("earth", "venom", "poison", "plague", "swamp", "carn")),
        ("Morte", ("death", "grim", "spectre", "undead", "nightmare")),
    )
    for elem, palavras in pistas:
        if any(p in nomes for p in palavras):
            return elem
    return None


def plano_boss(
    boss: str,
    cfg: Mapping[str, Any],
    historico_mortes: Mapping[str, Any] | None = None,
    diario_perigoso: bool = False,
) -> PlanoDefensivo:
    """Decide preventivamente Utamo, proteção física/elemental e limite de fuga para boss."""
    hist = dict((historico_mortes or {}).get(boss) or {})
    alto_risco_cfg = set(cfg.get("bosses_dano_alto", [])) | BOSSES_ALTO_RISCO_PADRAO
    hitkill = bool(hist.get("hitkill")) or (boss in alto_risco_cfg) or diario_perigoso
    if boss in cfg.get("bosses_dono_tranquilo", []):          # o dono desmarcou "perigoso" na janela: vale a dele
        hitkill = False

    elem_raw = hist.get("elemento_letal")
    elem = elem_raw if isinstance(elem_raw, str) else None
    colares = list(COLAR_ELEMENTAL.get(elem, ())) if elem else []
    if "stone skin amulet" not in colares:
        colares.append("stone skin amulet")

    motivos: list[str] = []
    if boss in alto_risco_cfg:
        motivos.append("boss de alto risco")
    if hist.get("hitkill"):
        motivos.append("histórico de hitkill/combo")
    if elem:
        motivos.append(f"elemento {elem}")

    return PlanoDefensivo(
        local=boss,
        eh_boss=True,
        utamo_modo="shield",
        utamo_limite=100,
        desligar_haste=True,
        aneis=list(PROTECAO_ANEIS) if hitkill else [],
        colares=colares if hitkill else [],
        imbuements_protecao=[],
        limite_fuga_hp=50 if hitkill else 35,
        motivo=", ".join(motivos) or "padrão boss",
    )


def plano_hunt(
    local: str,
    cfg: Mapping[str, Any],
    fichas_monstros: Mapping[str, Any] | None = None,
    historico_mortes: Mapping[str, Any] | None = None,
) -> PlanoDefensivo:
    """Define Utamo (shield <= 100% se perigosa, HP <= 90% se segura) e proteções de hunt."""
    hist = dict((historico_mortes or {}).get(local) or {})
    risco_cfg = bool(cfg.get("hunt", {}).get("risco_hitkill", False))
    perigoso = risco_cfg or bool(hist.get("hitkill")) or bool(hist.get("sem_utamo"))
    # Dono (20/12): onde os magos não morrem caçando, ele escolhe o HP do escudo (Grounds of Damnation: 75%).
    # Vale por cima do risco_hitkill; uma morte por hitkill ali apaga a escolha (hunt.py, ao anotar a morte).
    hp_dono = (cfg.get("hunt", {}).get("escudo_hp") or {}).get(local)
    escudo_shield = perigoso and not hp_dono

    imbus: list[tuple[str, str]] = []
    elem = hist.get("elemento_letal") or elemento_predominante_hunt(fichas_monstros)
    ignoradas = _imbuements.protecoes_ignoradas(cfg)
    motivo_extra = ""
    if elem and elem in IMBUEMENT_PROTECAO:
        linha_prot = IMBUEMENT_PROTECAO[elem]
        if linha_prot in ignoradas:
            motivo_extra = f"; proteção de {elem} ({linha_prot}) ignorada pelo custo"
        else:
            imbus.append(("armor#0", linha_prot))

    return PlanoDefensivo(
        local=local,
        eh_boss=False,
        utamo_modo="shield" if escudo_shield else "hp90",
        utamo_limite=100 if escudo_shield else int(hp_dono or 90),
        desligar_haste=False,
        aneis=list(PROTECAO_ANEIS) if perigoso else [],
        colares=(list(COLAR_ELEMENTAL.get(elem, ())) + ["stone skin amulet"]) if perigoso and elem else [],
        imbuements_protecao=imbus,
        limite_fuga_hp=35,
        motivo=(f"escudo com HP <= {hp_dono}% (escolha do dono)" if hp_dono and perigoso else "caçada com risco de hitkill" if perigoso else "caçada padrão") + motivo_extra,
    )


def ler_shield_hud(pagina: Pagina) -> tuple[int | None, int | None]:
    """Lê (atual, maximo) de 'Magic shield: 1241/4554' no HUD da aba."""
    titulo = str(pagina.js(SHIELD_HUD_JS) or "")
    m = re.search(r"Magic shield:\s*([\d.]+)\s*/\s*([\d.]+)", titulo, re.I)
    if not m:
        return None, None
    return int(m.group(1).replace(".", "")), int(m.group(2).replace(".", ""))
