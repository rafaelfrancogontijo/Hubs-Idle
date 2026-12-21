"""Anota os números e nomes que o jogo desenha na tela, com a cor. Só observa o desenho; não muda o jogo.

Uso: python dano.py MS 15     (liga, espera 15s e mostra o resumo)
"""
import collections
import json
import sys
import time

from explorar import contas

LIGAR = r"""(() => {
  if (window.__dano) { window.__dano.lista.length = 0; return 'já ativo'; }
  const lista = [], proto = CanvasRenderingContext2D.prototype, original = proto.fillText;
  proto.fillText = function (texto, ...resto) {
    if (lista.length < 5000) lista.push([Math.round(performance.now()), String(texto).slice(0, 60), String(this.fillStyle)]);
    return original.call(this, texto, ...resto);
  };
  window.__dano = {lista, original};
  return 'ativado';
})()"""
LER = "window.__dano ? window.__dano.lista.splice(0) : []"

if __name__ == "__main__":
    p = contas()[sys.argv[1]]
    print(p.js(LIGAR))
    time.sleep(float(sys.argv[2]))
    lista = p.js(LER)
    grupos = collections.Counter((t, cor) for _, t, cor in lista)
    print(len(lista), "textos desenhados")
    for (texto, cor), n in grupos.most_common(60):
        print(f"{n}x  {cor}  {texto}")
