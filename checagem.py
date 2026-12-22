"""Checagem automática da caçada (só lê): o que cada char está batendo de verdade serve para os monstros do local?

Lê o "Dano causado" do Analisador de caçada no RP (premium), compara o elemento de cada golpe com a resistência
média dos monstros do local (bosses.json) e avisa. Não troca nada no jogo.

Uso: python checagem.py
"""
from __future__ import annotations

from explorar import CHARS as NOMES
import json
import re
import time
from pathlib import Path
from typing import Any

import bosses
from cdp import Pagina
import fraquezas
from explorar import contas

AQUI = Path(__file__).parent
ARMAS = AQUI / "conhecimento" / "armas.json"            # {"nome da arma": "Elemento"}: só o que foi confirmado
ULTIMA = AQUI / "conhecimento" / "checagem.json"
DETALHE = AQUI / "conhecimento" / "dano_detalhe.jsonl"  # linhas cruas do detalhe, para medir resistência
LINHAS = r"""[...document.querySelectorAll('.dps-row')].filter(e => e.getBoundingClientRect().width)
  .map(e => [e.innerText, e.title])"""
FRACO = 70                                              # abaixo disto o monstro resiste: golpe desperdiçado
ELEMENTO = {n: e for tabela in (bosses.MAGIAS, bosses.FILLER) for lista in tabela.values() for n, _, e in lista}
ELEMENTO.update({"Avalanche Rune": "Gelo", "Great Fireball Rune": "Fogo", "Stone Shower Rune": "Terra",
                 "Thunderstorm Rune": "Energia", "Energy Strike": "Energia", "Flame Strike": "Fogo",
                 "Terra Strike": "Terra", "Ice Strike": "Gelo",
                 "Ataque básico": "Físico", "Basic Attack": "Físico"})

CLICAR = r"""((t) => { const b = [...document.querySelectorAll('button, [role=tab], span, div')].find(e => e.getBoundingClientRect().width
  && !e.children.length && e.textContent.trim().toUpperCase() === t); if (!b) return false; b.click(); return true; })(%s)"""
LINHA = r"""((nome) => { const e = [...document.querySelectorAll('.dps-row')].find(e => e.getBoundingClientRect().width && e.innerText.includes(nome));
  if (!e) return null; const r = e.getBoundingClientRect(); return [r.right - 12, r.y + r.height / 2]; })(%s)"""


def golpes(rp: Pagina, nome: str) -> list[str] | None:
    """Ações que o char usou nesta sessão, pela lista do analisador. None se a sessão ainda não abriu/populou."""
    rp.js(CLICAR % "'‹'")                           # volta à lista da party, se estiver num detalhe
    time.sleep(0.5)
    rp.js(CLICAR % "'DANO CAUSADO'")
    time.sleep(1)
    r = rp.js(LINHA % json.dumps(nome))
    if not r:
        return None
    for t in ("mouseMoved", "mousePressed", "mouseReleased"):
        rp.chamar("Input.dispatchMouseEvent", type=t, x=r[0], y=r[1],
                  button="none" if t == "mouseMoved" else "left", clickCount=1)
    bloco = ""
    for _ in range(4):
        time.sleep(0.8)
        texto = rp.js("document.body.innerText") or ""
        bloco = texto[texto.find("Analisador de caçada"):].partition("Total:")[0]
        if nome in bloco:
            break
    if nome not in bloco:
        return None
    try:                                          # só guarda o que já está na tela; falhar aqui não para a checagem
        linhas_cruas = rp.js(LINHAS)
        if linhas_cruas:
            with open(DETALHE, "a", encoding="utf-8") as f:
                f.write(json.dumps({"quando": time.strftime("%d/%m %H:%M:%S"), "char": nome,
                                    "linhas": linhas_cruas}, ensure_ascii=False) + "\n")
    except OSError:
        pass
    linhas = [l.strip() for l in bloco.split("\n") if l.strip()]
    achadas = [l for l in linhas if l in ELEMENTO or l == "Wand / rod"]
    if not achadas and any(re.search(r"\d+%|\bde dano\b", l) for l in linhas):
        return ["Ataque básico"]
    return achadas


def monstros(local: str) -> tuple[list[str], dict[str, Any]]:
    banco = json.loads((AQUI / "bosses.json").read_text(encoding="utf-8"))
    return banco.get("locais", {}).get(local, []), banco["monstros"]


def avisos(
    media: dict[str, float],
    usados: dict[str, list[str] | None],
    armas: dict[str, str],
    elementos: dict[str, str],
) -> list[str]:
    """usados = {char: [ações]}, armas = {char: arma equipada}. Devolve frases sobre o que está errado ou não se sabe."""
    saida: list[str] = []
    for c, lista in usados.items():
        if lista is None:
            continue
        if not lista:
            saida.append(f"{c}: não consegui ler o que está batendo")
            continue
        for acao in lista:
            elemento = elementos.get(armas.get(c, "")) if acao == "Wand / rod" else ELEMENTO[acao]
            if elemento is None:
                saida.append(f"{c}: elemento da arma {armas.get(c)} não confirmado")
            elif media.get(elemento, 100) < FRACO:
                o_que = f"a arma {armas.get(c)}" if acao == "Wand / rod" else acao
                saida.append(f"{c}: {o_que} é {elemento}, e os monstros só recebem {media[elemento]}%")
    return saida


def conferir(b: Any) -> None:
    local = b.cfg["hunt"]["local"]
    nomes, tabela = monstros(local)
    media = fraquezas.media(nomes, tabela)
    if not media:
        b.log(f"AVISO checagem: não tenho as resistências dos monstros de {local}")
        return
    try:
        elementos = json.loads(ARMAS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        elementos = {}
    if not all(c in b.abas for c in ("RP", "ED", "MS")):       # a conferência é das varinhas e magias de quem atira
        return
    rp = b.abas["RP"]
    usados = {c: golpes(rp, nome) for c, nome in NOMES.items() if c != "EK"}
    rp.js(CLICAR % "'‹'")
    rp.js(CLICAR % "'SESSÃO'")
    armas = {c: next((i["nome"].lower() for i in bosses.equipados(b.abas[c])
                      if i["nome"].lower() in bosses.ARMA_PADRAO.values() or i["nome"].lower() in elementos
                      or any(x in i["nome"].lower() for x in ("wand", "rod", "staff", "limb"))), "?")
             for c in ("ED", "MS")}
    lista = avisos(media, usados, armas, elementos)
    ULTIMA.parent.mkdir(exist_ok=True)
    ULTIMA.write_text(json.dumps({"quando": time.strftime("%d/%m %H:%M"), "local": local, "recebem": media,
                                  "golpes": usados, "armas": armas, "avisos": lista}, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    for frase in lista:
        b.log(f"AVISO checagem: {frase}")
    if not lista:
        b.log(f"checagem de {local}: tudo que os magos usam serve")


if __name__ == "__main__":
    import hunt
    bot: Any = hunt.Hunt(print)
    bot.log = print
    bot.conectar()
    conferir(bot)
