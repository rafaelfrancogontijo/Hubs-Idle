"""O Hub roda sozinho para a party escolhida (ao trocar de party e a cada 10 minutos): onde ela está, o que veste e
tem na Bolsa, o que está liberado e o bestiário da caçada. Só olha; não muda nada no jogo.
"""
from __future__ import annotations

import json
import os
import socket
import sys
import time

os.environ.setdefault("HUNTERA_PORTA", "9223")        # as telas são as do Hub

from ler_bestiario import AQUI, ocupado                 # noqa: E402

DETALHES = r"""(() => { const b = document.querySelector('.hud-hunt-details'); if (!b) return false; b.click(); return true; })()"""
LER_NOME = r"""(() => { const w = document.querySelector('.hunt-window.details-only'); if (!w || !w.getBoundingClientRect().width) return '';
  return w.innerText.split('\n').map(l => l.trim()).filter(Boolean).slice(0, 4).join('\n'); })()"""
FECHAR = r"""(() => { const w = document.querySelector('.hunt-window.details-only'); if (!w) return;
  [...w.querySelectorAll('button')].find(b => b.innerText.trim() === '×' || /close/i.test(b.className))?.click(); })()"""


def onde_esta(p, catalogo) -> str:
    """Nome da caçada em que o char está, pela janela "Detalhes da caçada"; "" se está na cidade."""
    if not p.js(DETALHES):
        return ""
    nome = ""
    for _ in range(10):
        time.sleep(0.3)
        texto = p.js(LER_NOME) or ""
        nome = next((l for l in texto.split("\n") if l in catalogo), "")
        if nome:
            break
    p.js(FECHAR)
    return nome


def anotar_local(nome: str) -> None:
    arq = AQUI / "config.json"
    cfg = json.loads(arq.read_text(encoding="utf-8"))
    if cfg["hunt"].get("local") != nome:                # o dono mudou no jogo: a party passa a mostrar e voltar para lá
        cfg["hunt"]["local"] = nome
        arq.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> None:
    if not (AQUI / "party.json").exists():               # a principal é cuidada pelo bot dela
        return
    trava = socket.socket()
    try:
        trava.bind(("127.0.0.1", 9251))                  # uma leitura de cada vez
    except OSError:
        return
    if ocupado():
        return
    from explorar import contas
    abas = contas(False)
    if not abas:
        return
    catalogo = json.loads((AQUI / "conhecimento" / "catalogo.json").read_text(encoding="utf-8"))
    local = ""
    for p in abas.values():
        local = local or onde_esta(p, catalogo)

    def passo(nome, funcao):
        try:
            funcao()
            print(nome, "ok")
        except Exception as erro:                        # uma leitura que falha não impede as outras
            print(nome, "falhou:", erro)

    if local:
        anotar_local(local)
        print("está em", local)
    import ler_bosses
    import ler_equipado
    import manual
    passo("equipamento", ler_equipado.main)
    passo("itens", manual.painel)
    if local:
        import ler_bestiario
        passo("bestiário", lambda: ler_bestiario.main(local))
    passo("bosses liberados", ler_bosses.main)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
