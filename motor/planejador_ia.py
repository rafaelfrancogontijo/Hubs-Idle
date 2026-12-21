"""Planejador preventivo e pós-morte usando Ollama local/remoto (7B na máquina em standby)."""
from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path
from typing import Any, Mapping

import arquivo_seguro
from motor import imbuements as _imbuements
from motor.defesa import COLAR_ELEMENTAL, IMBUEMENT_PROTECAO

SUGESTOES_ARQ = Path(__file__).resolve().parent.parent / "conhecimento" / "sugestoes_ia.json"

IMBUEMENTS_VALIDOS: frozenset[str] = frozenset(IMBUEMENT_PROTECAO.values())
COLARES_VALIDOS: frozenset[str] = frozenset(
    nome for opcoes in COLAR_ELEMENTAL.values() for nome in opcoes
) | {"stone skin amulet"}


def _api() -> str:
    return os.environ.get("HUNTERA_OLLAMA_API", "http://127.0.0.1:11434").rstrip("/")


def _modelo() -> str:
    return os.environ.get("HUNTERA_OLLAMA_MODELO", "qwen2.5:7b")


def disponivel(timeout: float = 2.0) -> bool:
    """True se o servidor Ollama configurado responder em /api/tags."""
    try:
        req = urllib.request.Request(_api() + "/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return int(getattr(r, "status", 200)) == 200
    except OSError:
        return False


def _chamar_json(prompt: str, schema: dict[str, Any], timeout: float = 30.0) -> dict[str, Any] | None:
    corpo = json.dumps({
        "model": _modelo(),
        "stream": False,
        "format": schema,
        "options": {"temperature": 0, "num_ctx": 4096},
        "messages": [{"role": "user", "content": prompt}],
    }).encode("utf-8")
    req = urllib.request.Request(_api() + "/api/chat", corpo, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            dados = json.load(r)
        conteudo = dados.get("message", {}).get("content", "")
        parsed = json.loads(conteudo)
        return parsed if isinstance(parsed, dict) else None
    except (OSError, ValueError, TypeError):
        return None


def validar_recomendacao(
    dados: Mapping[str, Any] | None,
    cfg: Mapping[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Aceita apenas campos válidos no catálogo real do Huntera (zero alucinação)."""
    if not isinstance(dados, Mapping):
        return None
    imb = dados.get("imbuement_protecao")
    colar = dados.get("colar")
    ignoradas = _imbuements.protecoes_ignoradas(cfg)
    imb_ok = imb if isinstance(imb, str) and imb in IMBUEMENTS_VALIDOS and imb not in ignoradas else None
    colar_ok = colar.lower() if isinstance(colar, str) and colar.lower() in COLARES_VALIDOS else None
    return {
        "risco_hitkill": bool(dados.get("risco_hitkill", False)),
        "imbuement_protecao": imb_ok,
        "colar": colar_ok,
        "justificativa": str(dados.get("justificativa", "")).strip()[:280],
    }


def planejar_preventivo(
    local: str,
    monstros: Mapping[str, Any],
    historico_mortes: Mapping[str, Any] | None = None,
    cfg: Mapping[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Consulta o modelo 7B antes de entrar em hunt/boss novo e devolve plano validado."""
    if not disponivel():
        return None
    resumo_monstros = {
        nome: {k: v for k, v in dict(ficha).items() if k in ("vida", "xp", "golpe", "res")}
        for nome, ficha in list(monstros.items())[:8]
        if isinstance(ficha, Mapping)
    }
    schema = {
        "type": "object",
        "required": ["risco_hitkill", "imbuement_protecao", "colar", "justificativa"],
        "properties": {
            "risco_hitkill": {"type": "boolean"},
            "imbuement_protecao": {"type": ["string", "null"]},
            "colar": {"type": ["string", "null"]},
            "justificativa": {"type": "string"},
        },
    }
    prompt = (
        f"Analise o local/boss '{local}' no Huntera Idle antes de a party entrar.\n"
        f"Monstros: {json.dumps(resumo_monstros, ensure_ascii=False)}\n"
        f"Histórico de mortes: {json.dumps((historico_mortes or {}).get(local, {}), ensure_ascii=False)}\n"
        f"Imbuements válidos: {sorted(IMBUEMENTS_VALIDOS)}\n"
        f"Colares válidos: {sorted(COLARES_VALIDOS)}\n"
        "Responda em JSON estrito indicando se há risco_hitkill para ED/MS, qual imbuement de proteção e colar usar."
    )
    bruto = _chamar_json(prompt, schema)
    validado = validar_recomendacao(bruto, cfg=cfg)
    if validado:
        atuais = arquivo_seguro.ler(SUGESTOES_ARQ, {})
        if isinstance(atuais, dict):
            atuais[local] = validado
            arquivo_seguro.gravar(SUGESTOES_ARQ, atuais)
    return validado


def diagnosticar_morte_ia(
    char: str,
    onde: str,
    ficha_texto: str,
    ultimas_linhas_log: list[str],
    cfg: Mapping[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Diagnostica morte com o modelo 7B sem alterar configurações destrutivas."""
    if not disponivel() or not ficha_texto.strip():
        return None
    schema = {
        "type": "object",
        "required": ["risco_hitkill", "imbuement_protecao", "colar", "justificativa"],
        "properties": {
            "risco_hitkill": {"type": "boolean"},
            "imbuement_protecao": {"type": ["string", "null"]},
            "colar": {"type": ["string", "null"]},
            "justificativa": {"type": "string"},
        },
    }
    prompt = (
        f"Personagem {char} morreu em '{onde}'. Analise a ficha e o log para prevenir a próxima morte.\n"
        f"Ficha:\n{ficha_texto[:1500]}\n"
        f"Log:\n" + "\n".join(ultimas_linhas_log[-15:]) + "\n"
        f"Imbuements válidos: {sorted(IMBUEMENTS_VALIDOS)}\nColares válidos: {sorted(COLARES_VALIDOS)}"
    )
    return validar_recomendacao(_chamar_json(prompt, schema), cfg=cfg)
