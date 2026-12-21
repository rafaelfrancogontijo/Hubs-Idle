"""Lê a "Ficha da morte" da última morte e guarda em conhecimento/mortes/. Só na cidade.

Uso: python morte.py ED
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from typing import Any

from arquivo_seguro import gravar, ler
from cdp import Pagina
from despachar import NA_CIDADE
from explorar import contas
from retirar import fechar_janelas

PASTA = Path(__file__).parent / "conhecimento" / "mortes"
ANALISE = Path(__file__).parent / "conhecimento" / "mortes_analise.json"
LISTA = Path(__file__).parent / "MORTES.md"      # o que o dono olha depois

ELEMENTOS_DANO = {
    "fire": "Fogo", "fogo": "Fogo",
    "ice": "Gelo", "gelo": "Gelo",
    "earth": "Terra", "terra": "Terra",
    "energy": "Energia", "energia": "Energia",
    "death": "Morte", "morte": "Morte",
    "physical": "Físico", "fisico": "Físico", "físico": "Físico",
    "holy": "Sagrado", "sagrado": "Sagrado",
}
CLICAR = r"""((texto) => { const b = [...document.querySelectorAll('button')].find(e => e.innerText.trim() === texto
  && (e.getBoundingClientRect().width || e.classList.contains('sheet-death-watch'))); if (!b) return false; b.click(); return true; })(%s)"""
POSICAO = r"""((texto) => { const b = [...document.querySelectorAll('button')].find(e => e.innerText.trim() === texto
  && e.getBoundingClientRect().width); if (!b) return null; const r = b.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })(%s)"""
# o menor bloco que tem o título e a lista de golpes; os detalhes de combate são abertos antes de ler
FICHA = r"""(() => { const tem = e => /Ficha da morte/i.test(e.textContent) && /Golpes que Acertaram/i.test(e.textContent);
  let j = document.body; for (let f; (f = [...j.children].find(tem)); ) j = f;
  if (j === document.body) return null;
  j.querySelectorAll('details').forEach(d => d.open = true);
  const linhas = j.textContent.length && j.innerText; return linhas ? {texto: linhas} : null; })()"""
DETALHE_ABA = r"""(() => { const d = document.querySelector('#char-death-detail');
  if (!d || !d.getBoundingClientRect().width) return null;
  d.querySelectorAll('details').forEach(x => x.open = true);
  const t = (d.innerText || '').trim();
  return /-\d+(?:\.\d+)?s/.test(t) || /Golpes que Acertaram/i.test(t) ? {texto: t} : null; })()"""


def clique(pagina: Pagina, texto: str) -> bool:
    """Clique de mouse de verdade: o botão da ficha não responde ao clique por código."""
    r = pagina.js(POSICAO % json.dumps(texto))
    if not r:
        return False
    for t in ("mouseMoved", "mousePressed", "mouseReleased"):
        pagina.chamar("Input.dispatchMouseEvent", type=t, x=r[0], y=r[1],
                      button="none" if t == "mouseMoved" else "left", clickCount=1)
    return True


def _abrir_aba_mortes(pagina: Pagina) -> None:
    if not pagina.js("!!(document.querySelector('.char-window')?.getBoundingClientRect().width)"):
        pagina.js("document.querySelector('#nav-character')?.click()")
        time.sleep(1.0)
    pagina.js("document.querySelector('#char-tab-deaths')?.click()")
    time.sleep(1.2)


def ficha(pagina: Pagina) -> tuple[dict[str, Any] | None, str]:
    fechar_janelas(pagina)
    try:
        _abrir_aba_mortes(pagina)
        # Caminho principal: detalhe direto em #char-panel-deaths (não sai do mundo e funciona em qualquer hora)
        if pagina.js("""(() => { const b = document.querySelector('#char-panel-deaths .char-death-toggle');
          if (!b) return false; if (b.getAttribute('aria-expanded') !== 'true') b.click(); return true; })()"""):
            for _ in range(8):
                time.sleep(0.4)
                det = pagina.js(DETALHE_ABA)
                if det:
                    return det, ""
        # Fallback: Replay "Rever Última Morte" (só na cidade)
        if pagina.js(NA_CIDADE) and pagina.js(CLICAR % json.dumps("Rever Última Morte")):
            time.sleep(3)
            try:
                if not pagina.js(FICHA) and not clique(pagina, "Ficha da morte"):
                    return None, "não achei 'Ficha da morte'"
                time.sleep(2)
                r = pagina.js(FICHA)
                return r, "" if r else "abri a ficha, mas não achei o texto dela"
            finally:
                pagina.js(CLICAR % json.dumps("Voltar para o mundo"))
                time.sleep(1.5)
        return None, "não consegui abrir o detalhe da última morte em #char-panel-deaths"
    finally:
        pagina.js("document.querySelector('#char-close')?.click()")
        fechar_janelas(pagina)


def _extrair_morto_por(linhas: list[str]) -> str | None:
    for idx, linha in enumerate(linhas):
        m = re.search(r"Morto por\s+(.+)$", linha, re.I)
        if m:
            return m.group(1).strip()
        if re.match(r"^\d{2}/\d{2}/\d{4},\s*\d{2}:\d{2}:\d{2}$", linha) and idx + 1 < len(linhas):
            cand = linhas[idx + 1].strip()
            if cand and cand != "×" and not re.match(r"^-\d", cand):
                return cand
    return None


def _extrair_golpes_multilinha(linhas: list[str]) -> list[tuple[int, str | None, float | None]]:
    """Lê triplas (-0.0s / Origem / Dano) da seção 'Os Golpes que Acertaram'."""
    golpes: list[tuple[int, str | None, float | None]] = []
    i = 0
    while i + 2 < len(linhas):
        m_tempo = re.match(r"^-(\d+(?:\.\d+)?)s$", linhas[i])
        if m_tempo:
            dano_str = linhas[i + 2]
            if re.match(r"^\d[\d.]*$", dano_str):
                valor = int(dano_str.replace(".", ""))
                golpes.append((valor, None, float(m_tempo.group(1))))
                i += 3
                continue
        i += 1
    return golpes


def analisar(texto: str | None, onde: str | None = None, vida_max: int | None = None) -> dict[str, Any] | None:
    """Analisa o texto da ficha da morte: identifica hitkill, combo letal, elemento letal e ausência de Utamo Vita."""
    if not texto:
        return None
    linhas = [l.strip() for l in texto.splitlines() if l.strip()]
    morto_por = _extrair_morto_por(linhas)
    por_elemento: dict[str, int] = {}
    golpes: list[tuple[int, str | None, float | None]] = []
    for linha in linhas:
        m = re.search(r"(\d[\d.]*)\s*(?:de\s+)?(?:dano\s+)?(?:de\s+)?(fogo|fire|gelo|ice|terra|earth|energia|energy|morte|death|f[ií]sico|physical|sagrado|holy)", linha, re.I)
        if not m:
            m = re.search(r"(fogo|fire|gelo|ice|terra|earth|energia|energy|morte|death|f[ií]sico|physical|sagrado|holy)\D{0,20}(\d[\d.]*)", linha, re.I)
            if m:
                elem_raw, dano_raw = m.group(1), m.group(2)
            else:
                continue
        else:
            dano_raw, elem_raw = m.group(1), m.group(2)
        valor = int(dano_raw.replace(".", ""))
        elem = ELEMENTOS_DANO.get(elem_raw.lower(), elem_raw.capitalize())
        golpes.append((valor, elem, None))
        por_elemento[elem] = por_elemento.get(elem, 0) + valor

    if not golpes:
        golpes = _extrair_golpes_multilinha(linhas)

    maior_golpe = max((v for v, _, _ in golpes), default=0)
    dano_total = sum(v for v, _, _ in golpes)
    com_tempo = [v for v, _, t in golpes if t is not None and t <= 2.0]
    combo_letal = sum(com_tempo) if com_tempo else maior_golpe
    elemento_letal = max(por_elemento, key=lambda k: por_elemento[k]) if por_elemento else None
    sem_utamo = bool(re.search(r"sem\s+utamo|magic\s+shield\s+(?:desligado|inativo|caiu)|mana\s+shield\s+(?:off|inactive)", texto, re.I))
    tem_detalhe_combate = bool(por_elemento) or bool(re.search(r"detalhes\s+de\s+combate", texto, re.I))
    if not sem_utamo and golpes and tem_detalhe_combate and not re.search(r"mana\s+absor|utamo|magic\s+shield", texto, re.I):
        sem_utamo = True
    hitkill = bool(
        (vida_max and combo_letal >= 0.75 * vida_max)
        or maior_golpe >= 1200
        or combo_letal >= 1500
        or (len(golpes) <= 2 and dano_total >= 1200)
    )
    partes: list[str] = []
    if combo_letal > maior_golpe and hitkill:
        partes.append(f"combo letal {combo_letal} em 2s (maior golpe {maior_golpe})")
    elif hitkill:
        alvo_desc = elemento_letal or morto_por or "dano"
        partes.append(f"hitkill ({maior_golpe} de {alvo_desc})")
    elif maior_golpe:
        partes.append(f"maior golpe {maior_golpe} ({elemento_letal or morto_por or 'misto'})")
    if sem_utamo:
        partes.append("sem utamo")
    res: dict[str, Any] = {
        "hitkill": hitkill,
        "sem_utamo": sem_utamo,
        "maior_golpe": maior_golpe,
        "combo_letal": combo_letal,
        "dano_total": dano_total,
        "elemento_letal": elemento_letal,
        "morto_por": morto_por,
        "resumo": ", ".join(partes) if partes else "ficha lida",
    }
    if onde:
        banco = ler(ANALISE, {})
        antigo = banco.get(onde, {})
        banco[onde] = {
            "hitkill": hitkill or antigo.get("hitkill", False),
            "sem_utamo": sem_utamo or antigo.get("sem_utamo", False),
            "elemento_letal": elemento_letal or antigo.get("elemento_letal"),
            "morto_por": morto_por or antigo.get("morto_por"),
            "maior_golpe": max(maior_golpe, antigo.get("maior_golpe", 0)),
            "combo_letal": max(combo_letal, antigo.get("combo_letal", 0)),
            "mortes": antigo.get("mortes", 0) + 1,
            "ultima": time.strftime("%d/%m %H:%M"),
        }
        gravar(ANALISE, banco)
    return res


def protecao_recomendada(onde: str) -> dict[str, Any]:
    """Devolve o histórico compilado de hitkill e elemento letal para um boss ou local."""
    return ler(ANALISE, {}).get(onde, {})


def anotar(char: str, onde: str, ficha_texto: str | None = None, quando: str | None = None) -> dict[str, Any] | None:
    """Uma linha por morte em MORTES.md; a ficha completa fica em conhecimento/mortes/."""
    if not LISTA.exists():
        LISTA.write_text("# Mortes para conferir\n\nMarque o que já olhou. A ficha completa fica em conhecimento/mortes/.\n\n",
                         encoding="utf-8")
    analise = analisar(ficha_texto, onde) if ficha_texto else None
    detalhe = f"ficha salva ({analise['resumo']})" if analise else ("ficha salva" if ficha_texto else "sem ficha (não consegui ler)")
    with open(LISTA, "a", encoding="utf-8") as f:
        f.write(f"- [ ] {quando or time.strftime('%d/%m %H:%M')} **{char}** em {onde}: {detalhe}\n")
    return analise


def guardar(pagina: Pagina, char: str) -> str | None:
    """Lê e grava a ficha. Devolve o texto, ou None."""
    r, erro = ficha(pagina)
    if not r:
        print(f"{char}: {erro}")
        return None
    PASTA.mkdir(parents=True, exist_ok=True)
    (PASTA / f"{time.strftime('%m-%d_%H%M')}_{char}.txt").write_text(r["texto"], encoding="utf-8")
    return str(r["texto"])


if __name__ == "__main__":
    c = sys.argv[1]
    print(guardar(contas()[c], c))
