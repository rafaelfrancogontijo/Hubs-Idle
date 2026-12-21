"""Fecha os avisos de campanha patrocinada assim que aparecem, clicando no "Fechar aviso" do próprio aviso.

A campanha é do aplicativo Idle Labs. Ela abre numa janela própria ("idle-campaign-popup"), criada na hora
pela janela principal e desenhada por ela: por isso o vigia fica na janela principal, que vê a outra nascer.
O vigia vale até a janela ser recarregada; o bot religa a cada volta.
Uso: python anuncios.py
"""
import cdp
from explorar import contas

VIGIA = r"""(() => {
  const fechar = doc => doc.querySelectorAll('button.il-cp-close, button[title="Fechar aviso"], button[aria-label="Fechar aviso"]')
    .forEach(b => { if (!b.dataset.fechado && (b.classList.contains('il-cp-close') || b.getBoundingClientRect().width)) {
      b.dataset.fechado = '1'; window.__avisosFechados = (window.__avisosFechados || 0) + 1; b.click(); } });
  const vigiar = doc => {                                   // sem temporizador: aba escondida atrasa o setTimeout
    const o = new MutationObserver(() => fechar(doc));
    o.observe(doc.documentElement, {childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'style', 'hidden']});
    fechar(doc);
    return o;
  };
  fechar(document);
  if (!window.__semAviso4 && document.body) {
    window.__semAviso?.disconnect?.();
    window.__semAviso4 = true;
    window.__semAviso = vigiar(document);
    if (location.protocol === 'idlelabs:') {                // a campanha nasce de um window.open desta janela
      const abrir = window.open.bind(window);
      window.open = (url, nome, opcoes) => { const j = abrir(url, nome, opcoes); if (j && nome === 'idle-campaign-popup') vigiar(j.document); return j; };
    }
  }
  return window.__avisosFechados || 0;
})()"""
_abertas = {}                                              # uma ligação por janela do aplicativo


def bloquear(pagina):
    """Liga o vigia na página e devolve quantos avisos já foram fechados nela."""
    return pagina.js(VIGIA)


def bloquear_app():
    """O mesmo nas janelas do próprio Idle Labs (não são as contas do jogo)."""
    alvos = [a for f in ("idlelabs://", "about:blank") for a in cdp.listar_paginas(filtro=f)]
    total = 0
    for alvo in alvos:
        url = alvo["webSocketDebuggerUrl"]
        try:
            if url not in _abertas:
                _abertas[url] = cdp.Pagina(url, timeout=10)
            total += bloquear(_abertas[url])
        except (OSError, RuntimeError):
            _abertas.pop(url, None)                        # janela fechou: tenta de novo na próxima volta
    return total


if __name__ == "__main__":
    for c, p in contas().items():
        print(c, bloquear(p))
    print("aplicativo", bloquear_app())
