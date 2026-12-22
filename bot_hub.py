"""O bot rodando dentro do Huntera Hub (porta 9223), sem janela própria.

O Hub liga este arquivo. "Desligar" cria conhecimento/parar.flag: o bot vai para a cidade, treina e sai.
"""
from __future__ import annotations

import os
import pathlib
import socket
import sys
import threading
import time

os.environ.setdefault("HUNTERA_PORTA", "9223")
from hunt import Hunt                                    # noqa: E402  (a porta vem antes do cdp)

PARAR = pathlib.Path(__file__).with_name("conhecimento") / "parar.flag"
PID = PARAR.with_name("bot.pid")


def vigiar_parada(bot: Hunt) -> None:
    while not PARAR.exists():
        time.sleep(2)
    PARAR.unlink(missing_ok=True)
    bot.parar.set()


def main() -> None:
    trava = socket.socket()
    try:
        from explorar import PARTY
        trava.bind(("127.0.0.1", PARTY.get("trava", 9229)))     # um bot por party
    except OSError:
        sys.exit("o bot do Hub já está ligado")
    PARAR.unlink(missing_ok=True)
    PARAR.with_name("ocupado.flag").unlink(missing_ok=True)   # sobra de um bot morto no meio dos bosses
    PID.write_text(str(os.getpid()), encoding="utf-8")       # o Hub adota o bot mesmo se não foi ele que ligou
    bot = Hunt(lambda linha: None)                       # o Hub lê o hunt.log
    threading.Thread(target=vigiar_parada, args=(bot,), daemon=True).start()
    bot.rodar()                                          # ele mesmo tenta de novo se não conseguir ligar
    PID.unlink(missing_ok=True)                          # saída normal; se o arquivo sobrar, o bot caiu e o Hub religa


if __name__ == "__main__":
    main()
