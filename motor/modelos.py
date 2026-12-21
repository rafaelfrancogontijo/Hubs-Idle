"""Modelos de estado, inventário, defesa preventiva e checklist pré-saída."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class EstadoBot(str, Enum):
    DESCONECTADO = "DESCONECTADO"
    RECONECTANDO = "RECONECTANDO"
    BOSSES = "BOSSES"
    TREINANDO = "TREINANDO"
    PREPARANDO_CIDADE = "PREPARANDO_CIDADE"
    CHECKLIST_PRE_SAIDA = "CHECKLIST_PRE_SAIDA"
    CACANDO = "CACANDO"
    DESPACHANDO = "DESPACHANDO"
    ENCERRANDO = "ENCERRANDO"


@dataclass(frozen=True)
class ItemSlot:
    nome: str
    qtd: int
    usado: bool = False


@dataclass(frozen=True)
class CharEstado:
    char: str
    cacando: bool
    na_cidade: bool
    carga: float | None
    stamina: float | None
    bless: str | None
    twitch: list[str]
    party: int
    reconectando: bool
    hp_pct: int | None = None
    mp_pct: int | None = None
    shield_atual: int | None = None
    shield_max: int | None = None


@dataclass(frozen=True)
class PlanoDefensivo:
    local: str
    eh_boss: bool
    utamo_modo: str            # "shield" (Magic shield <= limite%) ou "hp90" (HP <= limite%)
    utamo_limite: int          # 60 para Magic shield em boss/hitkill; 90 para HP em caçada segura
    desligar_haste: bool       # True em conjuntos de luta de boss (evita disputa de CD 2s)
    aneis: list[str] = field(default_factory=list)
    colares: list[str] = field(default_factory=list)
    imbuements_protecao: list[tuple[str, str]] = field(default_factory=list)
    limite_fuga_hp: int = 35
    motivo: str = ""


@dataclass(frozen=True)
class ChecklistItem:
    etapa: str
    char: str
    ok: bool
    detalhe: str
    corrigido: bool = False


@dataclass
class ChecklistResultado:
    ok: bool
    itens: list[ChecklistItem] = field(default_factory=list)
    falhas: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
