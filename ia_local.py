"""Pede um trabalho pesado (código, texto longo) a um modelo local do Ollama.

Uso: python ia_local.py <arquivo_do_pedido> <arquivo_da_resposta> [modelo]
"""
import json
import pathlib
import re
import sys
import time
import urllib.request

import ia

MODELO = "gemma4:12b"      # escreve; quem revisa é o qwen3.8:27b (prova de 14/12, pasta modelos)


def pedir(texto, modelo=MODELO):
    ia.garantir_servidor()
    corpo = {"model": modelo, "prompt": texto, "stream": False, "keep_alive": "2m",
             "options": {"num_ctx": 16384, "temperature": 0.2, "num_predict": 3500}}   # trava contra repetição sem fim
    if modelo.startswith(("qwen3.5", "qwen3.8", "gemma4")):
        corpo["think"] = False                  # sem "pensar alto": código direto e bem mais rápido
    pedido = urllib.request.Request(ia.API + "/api/generate", json.dumps(corpo).encode(),
                                    {"Content-Type": "application/json"})
    with urllib.request.urlopen(pedido, timeout=1800) as r:
        tudo = json.load(r)
    saida = tudo["response"]
    ns = 1e9
    print(f"{modelo}: carregar {tudo.get('load_duration', 0) / ns:.0f}s, "
          f"{tudo.get('eval_count', 0)} tokens a {tudo.get('eval_count', 0) / max(tudo.get('eval_duration', 1) / ns, 1e-9):.0f}/s", flush=True)
    return re.sub(r"^```[\w#+-]*\s*$\n?", "", saida, flags=re.M).strip() + "\n"    # tira as cercas de código


if __name__ == "__main__":
    inicio = time.time()
    resposta = pedir(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"), *sys.argv[3:4])
    pathlib.Path(sys.argv[2]).write_text(resposta, encoding="utf-8")
    print(f"{len(resposta.splitlines())} linhas em {time.time() - inicio:.0f}s -> {sys.argv[2]}")
