"""Mede quanto cada tela está parada: quadros desenhados e atraso de um relógio de 100 ms, em 5 segundos.

Uso: python atraso.py              (só mede)
     python atraso.py ED           (mede com a correção ligada só no ED)
     python atraso.py EK RP ED MS
"""
import sys

from explorar import contas, acordar

MEDIR = r"""new Promise(fim => { let quadros = 0, voltas = 0, pior = 0, ultimo = performance.now(); const t0 = ultimo;
  const quadro = () => { quadros++; if (performance.now() - t0 < 5000) requestAnimationFrame(quadro); }; requestAnimationFrame(quadro);
  const canal = new MessageChannel();                      // relógio que o navegador não freia, para encerrar a medida
  const relogio = () => { setTimeout(() => { const a = performance.now(); pior = Math.max(pior, a - ultimo - 100); ultimo = a; voltas++;
    if (a - t0 < 5000) relogio(); }, 100); }; relogio();
  canal.port1.onmessage = () => { const a = performance.now(); if (a - t0 < 5000) return canal.port2.postMessage(0);
    fim({tela: document.visibilityState, quadros, voltas, atraso_ms: Math.round(Math.max(pior, a - ultimo - 100))}); };
  canal.port2.postMessage(0); })"""

if __name__ == "__main__":
    abas = contas(acordado=False)
    for c, p in abas.items():
        if c in sys.argv[1:]:
            acordar(p)
    for c, p in abas.items():
        print(c, "(corrigida)" if c in sys.argv[1:] else "", p.js(MEDIR), flush=True)
