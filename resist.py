"""Calcula quanto o boss recebe de cada elemento pelo dano que saiu, e guarda em bosses.json.

Ainda falta a parte que LÊ os golpes no jogo (registro de combate): aqui só o cálculo e a gravação.
amostras = [(skill, elemento, dano que saiu), ...]; esperado = {skill: dano médio em alvo sem resistência}.
"""
import json
from pathlib import Path
from statistics import median

ARQUIVO = Path(__file__).parent / "bosses.json"
MINIMO_GOLPES = 8       # o dano varia de um golpe para outro: com poucos golpes a conta engana


def calcular(amostras, esperado):
    """{elemento: % recebida}. Mediana, para um crítico não distorcer. Elemento com poucos golpes fica de fora."""
    por_elemento = {}
    for skill, elemento, dano in amostras:
        if esperado.get(skill):
            por_elemento.setdefault(elemento, []).append(100 * dano / esperado[skill])
    return {e: round(median(v)) for e, v in por_elemento.items() if len(v) >= MINIMO_GOLPES}


def anotados(boss, arquivo=ARQUIVO):
    return json.loads(arquivo.read_text(encoding="utf-8")).get("medidos", {}).get(boss, {})


def anotar(boss, medidas, arquivo=ARQUIVO):
    """Só acrescenta ou atualiza o que foi medido; o resto continua guardado."""
    dados = json.loads(arquivo.read_text(encoding="utf-8"))
    dados.setdefault("medidos", {}).setdefault(boss, {}).update(medidas)
    arquivo.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
