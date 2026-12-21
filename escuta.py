"""Escuta só o que o jogo RECEBE do servidor numa aba, por alguns segundos. Não envia nada ao jogo.

Uso: python escuta.py MS 8 saida.jsonl
"""
import json
import sys
import time

from explorar import contas


def escutar(pagina, segundos):
    pagina.chamar("Network.enable")
    pagina.sock.settimeout(2)
    fim, quadros = time.time() + segundos, []
    while time.time() < fim:
        try:
            msg = pagina._mensagem()
        except TimeoutError:
            break
        if msg.get("method") == "Network.webSocketFrameReceived":
            quadros.append(msg["params"]["response"])
    pagina.sock.settimeout(45)
    pagina.chamar("Network.disable")
    return quadros


if __name__ == "__main__":
    char, segundos, destino = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    quadros = escutar(contas()[char], segundos)
    with open(destino, "w", encoding="utf-8") as f:
        for q in quadros:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")
    print(len(quadros), "mensagens recebidas")
