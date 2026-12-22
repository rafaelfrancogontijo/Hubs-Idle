"""A janela Modo bestiário chama ao abrir: lê (só lê, não desbloqueia) os monstros de uma caçada nos chars DESTA party
e guarda em conhecimento/bestiario_estado.json. Não encosta com boss ou preparo na cidade em andamento.

Uso: python ler_bestiario.py "Nome da caçada"
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("HUNTERA_PORTA", "9223")        # as telas são as do Hub

AQUI = Path(__file__).parent


def ocupado() -> bool:
    if (AQUI / "conhecimento" / "ocupado.flag").exists():
        return True
    try:
        estado = json.loads((AQUI / "conhecimento" / "estado.json").read_text(encoding="utf-8")).get("estado_motor", "")
    except (OSError, ValueError):
        return False
    return estado.startswith(("BOSS", "PREPARANDO"))


def main(local: str) -> None:
    if ocupado():
        print("ocupado")
        return
    import bestiario_modo as bm
    from explorar import contas
    res = bm.conferir(contas(), local, 1, desbloquear=False, log=lambda t: None)
    if not res.get("chars"):
        print(res.get("erro") or "nenhum char aberto")
        return
    estado = bm.ler_estado()
    antigo = estado.get("cacadas", {}).get(local, {})
    novo = bm._resumo(res)
    novo["nivel_alvo"] = antigo.get("nivel_alvo", 1)
    novo["completa"] = antigo.get("completa", False)     # quem decide se a meta foi batida é o bot
    novo["erros"] = [e for e in novo["erros"] if "sem aba" not in e]
    estado.setdefault("cacadas", {})[local] = novo
    bm._gravar(bm.ESTADO, estado)
    print(local, {m: v["abates"] for m, v in novo["monstros"].items()})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main(sys.argv[1])
