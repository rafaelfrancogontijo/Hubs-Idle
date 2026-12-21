from __future__ import annotations

import re
from typing import Iterable, Mapping, Sequence


def horas_restantes(leituras: Sequence[Sequence[float]]) -> float | None:
    if len(leituras) < 2:
        return None
    
    # Identificar o trecho após a última compra (subida de quantidade)
    inicio_idx = 0
    for i in range(1, len(leituras)):
        if leituras[i][1] > leituras[i-1][1]:
            inicio_idx = i
            
    trecho = leituras[inicio_idx:]
    if len(trecho) < 2:
        return None
    
    # Calcular ritmo de gasto no trecho
    primeira = trecho[0]
    ultima = trecho[-1]
    
    delta_tempo = ultima[0] - primeira[0]
    delta_qtd = primeira[1] - ultima[1]
    
    if delta_qtd <= 0 or delta_tempo <= 0:
        return None
    
    ritmo = delta_qtd / delta_tempo
    estoque_atual = ultima[1]
    
    horas = (estoque_atual / ritmo) / 3600
    return float(horas)

def anotar(historico: dict[str, list[list[float]]], chave: str, agora: float, quantidade: float) -> dict[str, list[list[float]]]:
    if chave not in historico:
        historico[chave] = []
    
    historico[chave].append([agora, quantidade])
    
    if len(historico[chave]) > 12:
        historico[chave] = historico[chave][-12:]
        
    return historico

def horas_do_slot(texto: str) -> float | None:
    if "Slot de imbuement vazio" in texto:
        return 0.0
    
    # Procurar o trecho "resta ..."
    match = re.search(r"resta\s+(.+)", texto)
    if not match:
        return None
    
    trecho = match.group(1)
    
    horas = 0.0
    minutos = 0.0
    
    # Extrair horas
    h_match = re.search(r"(\d+(?:\.\d+)?)\s*h", trecho)
    if h_match:
        horas = float(h_match.group(1))
    
    # Extrair minutos
    m_match = re.search(r"(\d+(?:\.\d+)?)\s*min", trecho)
    if m_match:
        minutos = float(m_match.group(1))
    
    if horas == 0.0 and minutos == 0.0:
        return None
    
    return horas + (minutos / 60.0)

def imbuements_acabando(
    painel: Sequence[Mapping[str, object]] | None,
    plano: Iterable[Sequence[str]],
    limite: float = 1.0,
) -> list[tuple[str, float]]:
    if not painel:
        return []
    
    resultado: list[tuple[str, float]] = []
    
    for lugar_id, nome_imbuement in plano:
        # Extrair o ID do item (ex: "helmet" de "helmet#0")
        item_id_base = lugar_id.split('#')[0]
        item_key = item_id_base[0] 
        
        for entrada in painel:
            if entrada["item"] == item_key:
                slots = entrada["slots"]
                if isinstance(slots, list):
                    for slot_str in slots:
                        if f"Powerful {nome_imbuement}" in slot_str:
                            horas = horas_do_slot(slot_str)
                            if horas is not None and horas < limite:
                                resultado.append((nome_imbuement, horas))
                                break
                            
    return resultado
