"""Especialista local em Huntera: junta o que o bot sabe e pergunta ao modelo do Ollama.

Uso: python especialista.py tabelas                  (refaz conhecimento/magias.md)
     python especialista.py revisar                  (sugestões em conhecimento/sugestoes.md)
     python especialista.py "o ED usa TPersonagem MS?"   (pergunta livre)
Ele só responde e sugere: nada é aplicado no jogo.
"""
import json
import re
import sys
import time

import banco
import ia
import registro

AQUI = registro.AQUI
PASTA = registro.PASTA
NOMES = {"EK": "Elite Knight", "RP": "Royal Paladin", "ED": "Elder Druid", "MS": "Master Sorcerer"}


def magias():
    """Só o que o jogo escreve na descrição: dano, mana, recarga e quem divide recarga."""
    dados = json.loads((AQUI / "skills.json").read_text(encoding="utf-8"))
    saida = ["# Ações lidas no jogo", "",
             "Dano = faixa escrita na descrição, para o personagem no momento da leitura (sem a resistência do alvo).",
             "Magias e runas de ataque dividem a mesma recarga de 2s: cada uso ocupa o lugar de outro.", ""]
    for c, nome_classe in NOMES.items():
        vistos, linhas = set(), []
        for item in dados.get(c, {}).get("grade", {}).values():
            nome, texto = item.get("nome", ""), item.get("detalhe", "")
            dano = re.search(r"Causa ([\d.]+)–([\d.]+) de dano", texto)
            if not dano or nome in vistos:
                continue
            vistos.add(nome)
            lo, hi = (int(v.replace(".", "")) for v in dano.groups())
            mana = re.search(r"(\d+) de mana", texto)
            cd = re.search(r"· (\d+)s ·", texto)
            divide = re.search(r"Divide o cooldown com ([^.]+)\.", texto)
            linhas.append(((lo + hi) // 2, f"| {nome} | {lo}–{hi} | {(lo + hi) // 2} | {mana.group(1) if mana else '-'} | "
                           f"{cd.group(1) + 's' if cd else '2s'} | {'área' if 'área' in texto else 'um alvo'} | "
                           f"{divide.group(1) if divide else ''} |"))
        if linhas:
            saida += [f"## {c} ({nome_classe})", "", "| Ação | Faixa | Média | Mana | Recarga | Alvo | Divide recarga |",
                      "|---|---|---|---|---|---|---|"] + [t for _, t in sorted(linhas, reverse=True)] + [""]
    PASTA.mkdir(exist_ok=True)
    (PASTA / "magias.md").write_text("\n".join(saida), encoding="utf-8")
    return "\n".join(saida)


def resumo_do_diario(ultimos=30):
    return "\n".join(json.dumps(r, ensure_ascii=False) for r in registro.ler()[-ultimos:]) or "(diário vazio)"


def contexto(pergunta):
    """Só as fichas do banco que tratam da pergunta (antes ia tudo, inteiro, em toda pergunta)."""
    return "FICHAS DO BANCO:\n" + (banco.buscar(pergunta, 9000) or "nenhuma ficha sobre isso")


def perguntar(pergunta):
    ia.garantir_servidor()
    sistema = ("Você é o especialista do jogo Huntera Idle deste jogador. Responda em português, curto. "
               "Use somente os dados fornecidos; se algo não estiver neles, diga que não foi medido. "
               "As regras do dono valem acima da sua opinião. Você sugere, não executa.")
    r = ia._pedir("/api/chat", {
        "model": ia.MODELO, "stream": False, "think": False, "keep_alive": "5m",
        "options": {"temperature": 0.2, "num_ctx": 16384},
        "messages": [{"role": "system", "content": sistema},
                     {"role": "user", "content": contexto(pergunta) + "\n\nPERGUNTA: " + pergunta}],
    }, espera=600)
    perguntar.tokens = r.get("prompt_eval_count")
    return r["message"]["content"].strip()


def revisar():
    texto = perguntar("Olhando o diário, liste no máximo 3 mudanças concretas que valem testar (conjunto, arma ou "
                      "condição), cada uma com o dado que a justifica. Se não houver dado suficiente, diga isso.")
    PASTA.mkdir(exist_ok=True)
    with open(PASTA / "sugestoes.md", "a", encoding="utf-8") as f:
        f.write(f"\n## {time.strftime('%d/%m %H:%M')} (não aplicadas: conferir antes)\n\n{texto}\n")
    return texto


if __name__ == "__main__":
    pedido = " ".join(sys.argv[1:])
    if pedido == "tabelas":
        print(magias())
    elif pedido == "revisar":
        print(revisar())
    elif pedido:
        print(perguntar(pedido))
    else:
        print(__doc__)
