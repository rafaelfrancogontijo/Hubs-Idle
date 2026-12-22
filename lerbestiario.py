"""Lê no Bestiary a ficha (vida, XP, golpe, resistências, figura) de todos os monstros das caçadas.

Usa a conta FARM, liberada para experimentos: os quatro seguem caçando. Só consulta a ficha, não marca nem compra nada.
Uso: python lerbestiario.py   (pode parar e rodar de novo: continua de onde estava)
"""
import json
import sys
import time

import cdp
import lutas
import perfil
from retirar import fechar_janelas

FIGURA = r"""(() => { const c = document.querySelector('.cyclopedia-window canvas.cyc-monster-art'); if (!c) return '';
  const d = c.getContext('2d')?.getImageData(0, 0, c.width, c.height).data; for (let i = 3; d && i < d.length; i += 4) if (d[i]) return c.toDataURL().split(',')[1]; return ''; })()"""


def farm():
    for aba in cdp.listar_paginas(9223):
        p = cdp.Pagina(aba["webSocketDebuggerUrl"], timeout=30)
        if "FARMZIM" in (p.js("document.querySelector('.header-character-id')?.innerText") or "").upper():
            return p
    raise SystemExit("não achei a FARM logada")


def esperar(p, expressao, segundos=4):
    fim = time.time() + segundos
    while time.time() < fim:
        r = p.js(expressao)
        if r:
            return r
        time.sleep(0.15)
    return None


def abrir(p):
    fechar_janelas(p)
    p.js("document.querySelector('#nav-cyclopedia').click()")
    time.sleep(1.5)
    p.js("[...document.querySelectorAll('.cyclopedia-window button')].find(e => /^bestiary$/i.test(e.innerText.trim()))?.click()")
    time.sleep(2)


def ler_ficha(p, nome):
    p.js("document.querySelector('.cyclopedia-window .cyc-back')?.click()")
    n = json.dumps(nome)
    if not esperar(p, "!!document.querySelector('.cyclopedia-window .cyc-cat-search, .cyclopedia-window .cyc-search')"):
        return None
    p.js("(() => { const i = document.querySelector('.cyclopedia-window .cyc-cat-search, .cyclopedia-window .cyc-search');"
         " i.value = %s; i.dispatchEvent(new Event('input', {bubbles: true})); })()" % n)
    cartao = ("(() => { const e = [...document.querySelectorAll('.cyclopedia-window button.cyc-entry-card')]"
              ".find(e => e.querySelector('.cyc-entry-name')?.textContent.trim() === %s); if (!e) return false; e.click(); return true; })()" % n)
    if not esperar(p, cartao):
        return None
    if not esperar(p, "document.querySelector('.cyclopedia-window h2')?.childNodes[0]?.textContent.trim() === %s" % n):
        return None
    lida = perfil.ficha_do_texto(p.js("document.querySelector('.cyclopedia-window').innerText") or "")
    if not (lida["vida"] and lida["res"]):
        return None
    figura = esperar(p, FIGURA, 1.5) or ""
    if figura:
        try:
            lutas.figura_animada(p, nome, ".cyclopedia-window canvas.cyc-monster-art")
        except Exception as e:
            print(f"  sem movimento de {nome}: {e}", flush=True)
    return {**lida, "figura": figura}


def main():
    catalogo = perfil.catalogo()
    nomes = sorted({m for i in catalogo.values() for m in i["monstros"]})
    fichas = perfil.ler(perfil.FICHAS, {})
    animar = "animar" in sys.argv      # relê também quem já tem ficha mas ainda não tem o movimento gravado
    faltam = [m for m in nomes if m not in fichas or (animar and not (lutas.ANIMADAS / f"{lutas.slug(m)}.gif").exists())]
    print(f"{len(nomes)} monstros nas caçadas, faltam {len(faltam)}", flush=True)
    p = farm()
    abrir(p)
    falhas = []
    for i, nome in enumerate(faltam, 1):
        if p.js("!!document.querySelector('.boss-hud')"):
            print("a FARM entrou num boss: parei", flush=True)
            break
        if not p.js("!!document.querySelector('.cyclopedia-window')"):
            abrir(p)
        lida = ler_ficha(p, nome)
        if lida:
            fichas = {**perfil.ler(perfil.FICHAS, {}), nome: lida}
            perfil.gravar(perfil.FICHAS, fichas)
        else:
            falhas.append(nome)
        if i % 25 == 0:
            print(f"  {i}/{len(faltam)}", flush=True)
    fechar_janelas(p)
    perfil.anotar_resistencias(nomes, fichas)
    print(f"lidas: {sum(m in fichas for m in nomes)} de {len(nomes)}; não li: {', '.join(falhas) or 'nenhum'}")


if __name__ == "__main__":
    main()
