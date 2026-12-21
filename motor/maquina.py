"""Máquina de estados finitos estilo ZeroBot para o ciclo principal do HunteraBot."""
from __future__ import annotations

import time
from typing import Any, Mapping, Protocol

from motor.modelos import EstadoBot


class ControladorCiclo(Protocol):
    cfg: dict[str, Any]
    inicio_sessao: float

    def log(self, texto: str) -> None: ...


def tempo_sessao_esgotado(
    inicio_sessao: float,
    cfg: Mapping[str, Any],
    agora: float | None = None,
) -> tuple[bool, float]:
    """Verifica limite `limites.rodar_horas` (0 = ilimitado). Devolve (esgotado, horas_decorridas)."""
    rodar_horas = float(cfg.get("limites", {}).get("rodar_horas", 0) or 0)
    if rodar_horas <= 0:
        return False, 0.0
    t_agora = time.time() if agora is None else agora
    decorridas = max(0.0, (t_agora - inicio_sessao) / 3600.0)
    return decorridas >= rodar_horas, decorridas


def inferir_estado(
    estados: Mapping[str, Mapping[str, Any]],
    em_bosses: bool = False,
    treinando: bool = False,
    encerrando: bool = False,
) -> EstadoBot:
    """Classifica o estado global do bot a partir da leitura dos quatro personagens."""
    if encerrando:
        return EstadoBot.ENCERRANDO
    if em_bosses:
        return EstadoBot.BOSSES
    if not estados:
        return EstadoBot.DESCONECTADO
    if any(e.get("reconectando") for e in estados.values()):
        return EstadoBot.RECONECTANDO
    cacando = sum(1 for e in estados.values() if e.get("cacando"))
    if cacando == len(estados) and cacando > 0:
        return EstadoBot.CACANDO
    if treinando:
        return EstadoBot.TREINANDO
    return EstadoBot.PREPARANDO_CIDADE
