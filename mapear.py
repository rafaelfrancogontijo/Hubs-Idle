"""Só lê: salva texto, botões e imagem da tela atual de cada conta. Não clica em nada.

Uso: python mapear.py [nome-da-etapa]
"""
import pathlib
import sys

from cdp import PORTA, Pagina, listar_paginas

ELEMENTOS = r"""
[...document.querySelectorAll('button,a,input,select,[role],[title],[aria-label],[data-testid],[onclick]')]
.map(e => { const r = e.getBoundingClientRect(); if (!r.width || !r.height) return null;
  return [e.tagName.toLowerCase(), (e.innerText || '').trim().replace(/\s+/g,' ').slice(0,60),
    e.getAttribute('aria-label') || '', e.title || '', e.dataset.testid || '', e.id,
    String(e.className).slice(0,80), Math.round(r.x)+','+Math.round(r.y)].join(' | '); })
.filter(Boolean).join('\n')
"""


def main(etapa="inicio"):
    porta = int(sys.argv[2]) if len(sys.argv) > 2 else PORTA
    filtro = sys.argv[3] if len(sys.argv) > 3 else "huntera.com.br"
    try:
        paginas = listar_paginas(porta, filtro)
    except OSError:
        sys.exit("Idle Labs não está com a porta de controle aberta. Use abrir_idle_labs.ps1.")
    if not paginas:
        sys.exit("Nenhuma conta do Huntera aberta.")
    raiz = pathlib.Path(__file__).parent / "mapa" / etapa
    for i, alvo in enumerate(paginas, 1):
        pasta = raiz / f"conta{i}"
        pasta.mkdir(parents=True, exist_ok=True)
        p = Pagina(alvo["webSocketDebuggerUrl"])
        try:
            (pasta / "texto.txt").write_text(p.js("document.body.innerText") or "", encoding="utf-8")
            (pasta / "elementos.txt").write_text(p.js(ELEMENTOS) or "", encoding="utf-8")
            try:
                (pasta / "tela.png").write_bytes(p.screenshot())
            except (OSError, RuntimeError) as e:
                print(f"conta{i}: sem imagem ({e})")
            print(f"conta{i}: salva em {pasta}")
        finally:
            p.fechar()


if __name__ == "__main__":
    main(*sys.argv[1:2])
