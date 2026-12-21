"""Lê o registro de Combate do chat. Só troca a aba do chat e volta para a que estava.

Uso: python combate.py MS [ED ...]
"""
import sys
import time

from explorar import contas

ABA = r"""((nome) => { const abas = [...document.querySelectorAll('.chat-tabs .chat-tab')].filter(e => e.getBoundingClientRect().width);
  const ativa = abas.find(e => e.classList.contains('active'))?.innerText.replace('×', '').trim() || '';
  const a = abas.find(e => e.innerText.replace('×', '').trim() === nome); if (!a) return {ok: false, ativa, abas: abas.map(e => e.innerText.trim())};
  a.click(); return {ok: true, ativa}; })('%s')"""
LINHAS = r"""(() => { const painel = [...document.querySelectorAll('.chat-panel')].find(p =>
    p.querySelector('.chat-tab.active')?.innerText.includes('Combate'));      // há mais de um painel de chat
  const m = painel?.querySelector('.chat-messages'); if (!m) return [];
  return [...m.children].slice(-60).map(e => e.innerText.replace(/\s+/g, ' ').trim()).filter(Boolean); })()"""


def ler(pagina):
    r = pagina.js(ABA % "Combate")
    if not r["ok"]:
        return None, r
    time.sleep(1.5)
    linhas = pagina.js(LINHAS)
    if r["ativa"] and r["ativa"] != "Combate":
        pagina.js(ABA % r["ativa"].replace("'", "\\'"))
    return linhas, r


if __name__ == "__main__":
    abas = contas()
    for c in sys.argv[1:] or ["MS"]:
        linhas, info = ler(abas[c])
        print(f"===== {c} ({len(linhas) if linhas is not None else 'sem aba Combate: ' + str(info)})")
        for x in (linhas or [])[-30:]:
            print(x)
