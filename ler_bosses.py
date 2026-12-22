"""A janela Bosses chama ao abrir: lê o "Antes de partir" de cada boss nos chars DESTA party (só lê)."""
from __future__ import annotations

import os
import sys
import time
import types

os.environ.setdefault("HUNTERA_PORTA", "9223")        # as telas são as do Hub

from ler_bestiario import ocupado                      # noqa: E402


def main() -> None:
    import bosses
    from explorar import contas
    arq = bosses.REQUISITOS
    if ocupado() or (arq.exists() and time.time() - arq.stat().st_mtime < 3600):
        print("recente ou ocupado")
        return
    if arq.exists():
        os.utime(arq, (0, 0))                          # o bot lê uma vez por dia; aqui o dono pediu agora
    bosses.ler_requisitos(types.SimpleNamespace(abas=contas(False)))
    print("lido")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
