"""Guarda uma cópia da tela de recompensa do boss quando ela aparece. Só lê: não clica em nada.

Uso: python gravar_recompensa.py          (liga o gravador nos quatro)
     python gravar_recompensa.py --ler    (salva o que foi gravado em conhecimento/recompensa_<CHAR>.json)
O gravador some se a página for recarregada; o que já foi gravado continua.
"""
import json
import sys
from pathlib import Path

from explorar import contas

GRAVADOR = r"""(() => {
  window.__gravaPremio?.disconnect();
  let ultimo = 0;
  const olhar = () => {
    if (performance.now() - ultimo < 500) return;
    ultimo = performance.now();
    let e = [...document.querySelectorAll('button')].find(b => b.textContent.trim() === 'Continuar' && b.getBoundingClientRect().width);
    if (!e) return;
    // sobe do botão até a janela que o contém, sem chegar na página inteira
    while (e.parentElement && e.parentElement !== document.body && e.parentElement.outerHTML.length < 60000) e = e.parentElement;
    localStorage.setItem('bot_recompensa', JSON.stringify({quando: new Date().toLocaleString('pt-BR'),
      texto: e.innerText.slice(0, 4000), html: e.outerHTML}));
  };
  localStorage.removeItem('bot_recompensa');
  window.__gravaPremio = new MutationObserver(olhar);
  window.__gravaPremio.observe(document.body, {childList: true, subtree: true, characterData: true});
  return 'ativado';
})()"""


if __name__ == "__main__":
    pasta = Path(__file__).parent / "conhecimento"
    for c, p in contas().items():
        if "--ler" not in sys.argv:
            print(c, p.js(GRAVADOR))
            continue
        r = p.js("localStorage.getItem('bot_recompensa')")
        if r:
            (pasta / f"recompensa_{c}.json").write_text(r, encoding="utf-8")
            d = json.loads(r)
            print(c, d["quando"], "|", d["texto"].replace("\n", " / ")[:600])
        else:
            print(c, "nada gravado")
