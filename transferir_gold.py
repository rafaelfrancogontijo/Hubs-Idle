"""Transfere o excedente de gold acima de 5kk para uma conta destino (padrão: RP), só na cidade.

Uso: python transferir_gold.py [DESTINO] [RESERVA]
Ex.: python transferir_gold.py RP 5000000
"""
from __future__ import annotations

import io
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

from cdp import Pagina
from despachar import NA_CIDADE
from explorar import contas
from retirar import fechar_janelas

AQUI = Path(__file__).parent
RESERVA_PADRAO = 5_000_000
OCUPADO = AQUI / "conhecimento" / "transferindo.flag"
GOLD_JS = r"""(() => {
  const t = document.querySelector('#header-gold, .header-gold-count, .inventory-gold-amount')?.innerText || '';
  const n = t.replace(/\D/g, '');
  return n ? parseInt(n, 10) : null;
})()"""
NOME_CHAR_JS = r"""(() => {
  const el = document.querySelector('.header-character-id, .character-name');
  if (!el) return '';
  return el.innerText.split('\n')[0].replace(/\s*LV\s*\d+.*/i, '').trim();
})()"""
# o nome é uma imagem no mapa; o que dá para achar é a barra de vida verde logo abaixo dele
BARRAS = r"""(async (foto) => {
  // o mapa é WebGL: lê as cores numa cópia feita a partir da foto da tela
  const img = new Image(); img.src = 'data:image/png;base64,' + foto; await img.decode();
  const w = img.width, h = img.height, tela = new OffscreenCanvas(w, h), ctx = tela.getContext('2d', {willReadFrequently: true});
  ctx.drawImage(img, 0, 0);
  const d = ctx.getImageData(0, 0, w, h).data, escala = innerWidth / w;
  const verde = i => d[i + 1] > 140 && d[i] < 90 && d[i + 2] < 90;
  const achadas = [];
  for (let y = 0; y < h; y++) {
    let ini = -1;
    for (let x = 0; x <= w; x++) {
      if (x < w && verde((y * w + x) * 4)) { if (ini < 0) ini = x; continue; }
      const n = x - ini;
      if (ini >= 0 && n >= 40 && n <= 90) {
        const p = [(ini + n / 2) * escala, y * escala];
        if (!achadas.some(a => Math.abs(a[0] - p[0]) < 20 && Math.abs(a[1] - p[1]) < 20)) achadas.push(p);
      }
      ini = -1;
    }
  }
  return achadas.filter(p => document.elementFromPoint(p[0], p[1] + 70)?.tagName === 'CANVAS');
})(%s)"""


def barras(p: Pagina) -> list[list[float]]:
    return p.js(BARRAS % json.dumps(p.chamar("Page.captureScreenshot", format="png")["data"])) or []

MENU = r"""(() => { const vis = e => e.getBoundingClientRect().width && !e.children.length;
  const itens = [...document.querySelectorAll('[class*=context] *')].filter(vis);
  const t = itens.find(e => /^trade$/i.test(e.textContent.trim()));
  if (!t) return null; const r = t.getBoundingClientRect();
  return {titulo: itens[0].textContent.trim(), x: r.x + r.width / 2, y: r.y + r.height / 2}; })()"""
# o jogo deixa janelas de trade antigas escondidas na página: só vale a visível
JANELA = "[...document.querySelectorAll('.trade-session-window')].find(w => w.getBoundingClientRect().width)"
CENTRO = """((w) => { if (!w) return null; const e = %s; if (!e) return null; const r = e.getBoundingClientRect();
  return r.width ? [r.x + r.width / 2, r.y + r.height / 2] : null; })(""" + JANELA + ")"
BOTAO = "[...w.querySelectorAll('button')].find(b => b.innerText.trim() === %r && !b.disabled)"
CONVITE = r"""(() => { const b = [...document.querySelectorAll('.invite-actions button, .invite-footer button')].find(
  b => b.innerText.trim() === 'TRADE' && b.getBoundingClientRect().width); if (!b) return false; b.click(); return true; })()"""
CANCELAR_TREINO = r"""(() => { const b = [...document.querySelectorAll('.pending-toast button, .system-toast button')].find(
  b => b.innerText.trim() === 'Cancelar' && b.getBoundingClientRect().width); if (b) b.click(); })()"""


def mouse(p: Pagina, x: float, y: float, botao: str = "left", cliques: int = 1) -> None:
    """Clique de verdade: o mapa do jogo ignora eventos criados por script."""
    for tipo in ("mouseMoved", "mousePressed", "mouseReleased"):
        p.chamar("Input.dispatchMouseEvent", type=tipo, x=x, y=y,
                 button="none" if tipo == "mouseMoved" else botao, clickCount=cliques)


def clicar_na_janela(p: Pagina, seletor: str) -> bool:
    ponto = p.js(CENTRO % seletor)
    if ponto:
        mouse(p, *ponto)
    return bool(ponto)


def fechar_menu(p: Pagina) -> None:
    mouse(p, 1200, 33)                     # barra do topo: fecha o menu sem fazer o personagem andar
    time.sleep(0.3)


def propria_e_outras(p: Pagina) -> tuple[list[float], list[list[float]]]:
    """Separa a barra do próprio personagem (a tela é centrada nele) das demais."""
    centro = p.js("[innerWidth / 2, innerHeight * 0.4]")
    vistas = sorted(barras(p), key=lambda b: (b[0] - centro[0]) ** 2 + (b[1] - centro[1]) ** 2)
    if not vistas or abs(vistas[0][0] - centro[0]) > 80 or abs(vistas[0][1] - centro[1]) > 80:
        return centro, vistas          # a própria barra não foi vista
    return vistas[0], vistas[1:]


def menu_no_personagem(p: Pagina, x: float, y: float) -> dict[str, Any] | None:
    """Clica com o direito no desenho embaixo da barra (x, y) e devolve o menu, se abrir um."""
    for dx, dy in ((-10, 80), (5, 55), (-25, 100)):
        fechar_menu(p)
        mouse(p, x + dx, y + dy, "right")
        time.sleep(0.5)
        menu = p.js(MENU)
        if menu:
            return menu
    return None


def vizinhos(p: Pagina, nomes: set[str]) -> dict[str, tuple[float, float]]:
    """Quais dos `nomes` aparecem nesta tela e a que distância: {nome: (dx, dy)}."""
    propria, outras = propria_e_outras(p)
    achados: dict[str, tuple[float, float]] = {}
    for x, y in outras[:8]:
        menu = menu_no_personagem(p, x, y)
        if menu and menu["titulo"].lower() in nomes:
            achados[menu["titulo"].lower()] = (x - propria[0], y - propria[1])
    fechar_menu(p)
    return achados


def caminho(abas: dict[str, Pagina], origem: str, nomes: dict[str, str], alvo: str) -> tuple[float, float] | None:
    """Distância de `origem` até o nome `alvo`, somando quem vê quem. None se ninguém liga os dois."""
    conhecidos: dict[str, tuple[float, float]] = {nomes[origem]: (0.0, 0.0)}
    fila: list[str] = [origem]
    conta_de = {n: c for c, n in nomes.items()}
    while fila:
        c = fila.pop(0)
        bx, by = conhecidos[nomes[c]]
        for nome, (dx, dy) in vizinhos(abas[c], set(conta_de)).items():
            if nome not in conhecidos:
                conhecidos[nome] = (bx + dx, by + dy)
                fila.append(conta_de[nome])
        if alvo in conhecidos:
            return conhecidos[alvo]
    return None


def andar(p: Pagina, dx: float, dy: float) -> tuple[float, float]:
    """Dá um passo curto na direção (dx, dy) e devolve o que ainda falta (clique longe demais o jogo ignora)."""
    propria, _ = propria_e_outras(p)
    parte = min(1.0, 400 / max(abs(dx), abs(dy), 1))
    fechar_menu(p)
    mouse(p, propria[0] - 10 + dx * parte, propria[1] + 80 + dy * parte)
    time.sleep(6)
    return dx * (1 - parte), dy * (1 - parte)


def pedir_trade(abas: dict[str, Pagina], origem: str, destino: str, nomes: dict[str, str]) -> str:
    """Chega perto do destino e pede o trade. Devolve 'ok' ou o motivo."""
    p_orig, p_dest, alvo = abas[origem], abas[destino], nomes[destino]
    for c in (origem, destino):            # treinando o personagem não anda; o bot volta a treinar depois
        abas[c].js(CANCELAR_TREINO)
        fechar_janelas(abas[c])
    time.sleep(1)
    motivo = "não achei o caminho até o destino"
    falta = None                           # o que restava da última vez, se ninguém mais se enxergar
    for _ in range(10):
        propria, outras = propria_e_outras(p_orig)
        menu: dict[str, Any] | None = None
        barra: tuple[float, float] | None = None
        for x, y in outras[:8]:
            m = menu_no_personagem(p_orig, x, y)
            if m and m["titulo"].lower() == alvo:
                menu, barra = m, (x, y)
                break
        if menu is not None and barra is not None:
            mouse(p_orig, menu["x"], menu["y"])
            for _ in range(8):
                time.sleep(0.4)
                if p_dest.js(CONVITE):
                    return "ok"
            motivo = "o pedido não chegou (longe demais?)"
            andar(p_orig, barra[0] - propria[0], barra[1] - propria[1])
            continue
        fechar_menu(p_orig)
        distancia = caminho(abas, origem, nomes, alvo)
        if not distancia:                  # a origem não enxerga ninguém que ligue: procura a partir do destino
            volta = caminho(abas, destino, nomes, nomes[origem])
            if volta is not None:
                distancia = (-volta[0], -volta[1])
        distancia = distancia or falta
        if not distancia or max(abs(distancia[0]), abs(distancia[1])) < 60:
            return motivo
        falta = andar(p_orig, *distancia)
    return motivo


def calcular_excedente(gold_atual: int | None, reserva: int = RESERVA_PADRAO) -> int:
    """Devolve quanto pode transferir mantendo pelo menos `reserva` gp na conta."""
    if gold_atual is None or gold_atual <= reserva:
        return 0
    return int(gold_atual - reserva)


def transferir_de(abas: dict[str, Pagina], origem: str, destino: str, reserva: int = RESERVA_PADRAO) -> str:
    p_orig, p_dest = abas[origem], abas[destino]
    if not p_orig.js(NA_CIDADE) or not p_dest.js(NA_CIDADE):
        return f"{origem}: pulado (precisa que {origem} e {destino} estejam na cidade)"
    gold, antes_dest = p_orig.js(GOLD_JS), p_dest.js(GOLD_JS)
    excedente = calcular_excedente(gold, reserva)
    if excedente <= 0:
        return f"{origem}: saldo {gold or 0:,} gp (nada acima da reserva de {reserva:,} gp)".replace(",", ".")
    nomes = {c: (p.js(NOME_CHAR_JS) or "").lower() for c, p in abas.items()}
    if not nomes[destino]:
        return f"{origem} -> {destino}: não li o nome do destino"
    r = pedir_trade(abas, origem, destino, {c: n for c, n in nomes.items() if n})
    if r != "ok":
        return f"{origem} -> {destino}: {r}"
    time.sleep(2.5)

    def desistir(motivo: str) -> str:
        clicar_na_janela(p_orig, BOTAO % "Cancelar")
        return f"{origem} -> {destino}: {motivo}; nada foi transferido"

    campo: list[float] | None = p_orig.js(CENTRO % "w.querySelector('.trade-gold-field input')")
    if not campo or not p_dest.js(CENTRO % "w"):
        return desistir("a janela de trade não abriu")
    mouse(p_orig, campo[0], campo[1], cliques=3)
    p_orig.chamar("Input.insertText", text=str(excedente))
    time.sleep(0.5)
    p_orig.js(f"((w) => w.querySelector('.trade-gold-field input').dispatchEvent(new Event('change', {{bubbles: true}})))({JANELA})")
    time.sleep(1.5)
    visto = p_dest.js(f"((w) => w?.querySelector('.trade-offer-theirs')?.innerText || '')({JANELA})")
    if f"{excedente:,}".replace(",", ".") not in visto:
        return desistir("o destino não vê o valor certo")
    for p in (p_orig, p_dest):
        if not clicar_na_janela(p, "w.querySelector('.trade-ready-box')"):
            return desistir("não marquei a oferta como pronta")
        time.sleep(1.2)
    if not (clicar_na_janela(p_orig, BOTAO % "Confirmar o trade") and clicar_na_janela(p_dest, BOTAO % "Confirmar o trade")):
        return desistir("o botão de confirmar não liberou")
    time.sleep(4)
    saiu, chegou = gold - (p_orig.js(GOLD_JS) or 0), (p_dest.js(GOLD_JS) or 0) - antes_dest
    if saiu != excedente or chegou != excedente:
        return f"{origem} -> {destino}: CONFIRA, saiu {saiu:,} e chegou {chegou:,} (esperado {excedente:,})".replace(",", ".")
    return f"{origem} -> {destino}: transferido {excedente:,} gp (reserva {reserva:,} gp)".replace(",", ".")


def transferir_todos(destino: str = "RP", reserva: int = RESERVA_PADRAO) -> list[str]:
    abas = contas()
    if destino not in abas:
        return [f"Conta destino '{destino}' não encontrada."]
    relatorio: list[str] = []
    OCUPADO.write_text(str(time.time()), encoding="utf-8")      # o bot espera a transferência terminar
    for c in abas:
        if c == destino:
            continue
        linha = transferir_de(abas, c, destino, reserva)
        relatorio.append(linha)
        with open(AQUI / "hunt.log", "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%d/%m %H:%M:%S')}  {linha}\n")
    OCUPADO.unlink(missing_ok=True)
    return relatorio


if __name__ == "__main__":
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    dest = sys.argv[1] if len(sys.argv) > 1 else "RP"
    res = int(sys.argv[2]) if len(sys.argv) > 2 else RESERVA_PADRAO
    print("\n".join(transferir_todos(dest, res)))
