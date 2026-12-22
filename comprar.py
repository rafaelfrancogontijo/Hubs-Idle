"""Compra no leilão, com teto de preço por unidade.

Uso: python comprar.py <CHAR> "<item>" <quantidade> <teto>
Para na primeira coisa estranha e nunca repete uma confirmação.
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Callable

from cdp import Pagina
from explorar import CLICAR, contas
from leilao import FOCAR, ITEM, TELA

VISIVEL = "[...document.querySelectorAll(%s)].find(e => e.getBoundingClientRect().width)"
# o gold está no cabeçalho; o primeiro número do texto da página pode ser a contagem de Huntera Coin (RP, 21/12: lia 1.055 e achava que a compra falhou)
GOLD = r"""(()=>{const e=document.querySelector('.header-gold-count, #header-gold, .inventory-gold-amount'); if (e) return e.innerText.trim();
  const m=document.body.innerText.match(/\n(\d{1,3}(\.\d{3})+)\n/); return m?m[1]:''})()"""
PAINEL = r"""(()=>{const w=[...document.querySelectorAll('.market-accept')].find(e=>e.getBoundingClientRect().width);
 if(!w) return null; return {termos:w.querySelector('.market-accept-terms').innerText,
 total:w.querySelector('.market-accept-total').innerText, qtd:w.querySelector('input').value,
 titulo:document.querySelector('.market-accept-lead').innerText}})()"""


def numero(texto: str) -> int:
    return int(re.sub(r"\D", "", texto) or 0)


def clicar(p: Pagina, seletor: str) -> bool:
    return bool(p.js("(()=>{const e=%s; if(!e) return false; e.click(); return true})()" % (VISIVEL % json.dumps(seletor))))


def abrir_item(p: Pagina, item: str) -> None:
    if not p.js("!!" + VISIVEL % json.dumps(".market-take.buy")):
        clicar(p, "#nav-store")
        time.sleep(2)
        p.js(CLICAR % (json.dumps("LEILÃO"), '""'))
        time.sleep(2)
    if not p.js(FOCAR):
        sys.exit("não consegui abrir o leilão")
    p.chamar("Input.insertText", text=item)
    time.sleep(2)
    if not p.js(f"{ITEM}({item!r})"):
        sys.exit(f"{item}: não encontrado no leilão")
    time.sleep(2.5)


LOG: Callable[[str], Any] = print                     # o bot troca pelo registro dele


def anotar_preco(item: str, preco: int) -> None:
    """Histórico de preços pagos, no mesmo arquivo do Huntera Coin."""
    with open(Path(__file__).with_name("precos.csv"), "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M')};{item};{preco}\n")


def calcular_custo_ofertas(texto_tela: str, qtd: int) -> tuple[int | None, int]:
    """Calcula o custo nas ofertas mais baratas de leilao.TELA sem comprar nada."""
    if not texto_tela:
        return (0, 0) if qtd <= 0 else (None, 0)
    ofertas: list[tuple[int, int]] = []
    for bloco in re.split(r"[|\n]+", texto_tela):
        linha = bloco.strip()
        if not linha:
            continue
        cols = [c.strip() for c in linha.split("\t") if c.strip()]
        disp = preco = 0
        if len(cols) >= 4 and re.fullmatch(r"[\d.]+", cols[1]) and re.fullmatch(r"[\d.]+", cols[2]):
            disp, preco = numero(cols[1]), numero(cols[2])
        else:
            m = re.search(r"(\d[\d.]*)\s+(\d[\d.]*)\s+(\d[\d.]*)$", linha)
            if m:
                disp, preco = numero(m.group(1)), numero(m.group(2))
        if disp > 0 and preco > 0:
            ofertas.append((preco, disp))
    if not ofertas:
        return (0, 0) if qtd <= 0 else (None, 0)
    ofertas.sort(key=lambda x: x[0])
    menor_preco = ofertas[0][0]
    if qtd <= 0:
        return 0, menor_preco
    restante = qtd
    total = 0
    for preco, disp in ofertas:
        pegar = min(restante, disp)
        total += pegar * preco
        restante -= pegar
        if restante == 0:
            return total, menor_preco
    return None, menor_preco


def cotar_item(p: Pagina, item: str, qtd: int) -> tuple[int | None, int]:
    """Abre o item no leilão apenas para leitura e devolve (custo_total | None, menor_unit)."""
    try:
        abrir_item(p, item)
    except SystemExit:
        return None, 0
    texto = str(p.js(TELA) or "")
    return calcular_custo_ofertas(texto, qtd)


def comprar(
    p: Pagina,
    item: str,
    falta: int,
    teto: int | None,
    maximo_total: int | None = None,
) -> tuple[int, int, int]:
    import pendencias
    if not pendencias.gasto_liberado(f"compra:{item}", f"Comprar {falta}x {item} com gold?"):
        LOG(f"{item}: esperando o seu OK para comprar")
        return 0, 0, falta
    abrir_item(p, item)
    comprado = gasto = 0
    while falta > 0:
        if not clicar(p, ".market-take.buy"):
            LOG("sem oferta de venda")
            break
        time.sleep(1)
        painel = p.js(PAINEL)
        if not painel:
            LOG("painel de compra não abriu")
            break
        preco, disponivel = [numero(t) for t in painel["termos"].split("·")[:2]]
        if teto is None:                     # sem teto definido: até 25% acima da menor oferta
            teto = int(preco * 1.25)
        if maximo_total and gasto + min(falta, disponivel) * preco > maximo_total:
            LOG(f"gasto passaria de {maximo_total}")
            break
        if preco > teto:
            LOG(f"oferta mais barata ({preco}) passa do teto ({teto})")
            break
        qtd = min(falta, disponivel)
        p.js("(()=>{const i=%s; i.focus(); i.select()})()" % (VISIVEL % json.dumps(".market-accept input")))
        p.chamar("Input.insertText", text=str(qtd))
        time.sleep(1)
        painel = p.js(PAINEL)
        if not painel or numero(painel["qtd"]) != qtd or numero(painel["total"]) != qtd * preco:
            LOG(f"painel não confere, nada confirmado: {painel}")
            break
        antes = numero(p.js(GOLD))
        clicar(p, ".market-accept .market-primary")
        time.sleep(3)
        pago = antes - numero(p.js(GOLD))
        if pago != qtd * preco:
            LOG(f"ATENÇÃO: gold mudou {pago}, esperado {qtd * preco}. Parando.")
            break
        LOG(f"comprado {qtd} x {item} a {preco}")
        anotar_preco(item, preco)
        falta -= qtd
        comprado += qtd
        gasto += pago
    return comprado, gasto, falta


if __name__ == "__main__":
    char, item, quantidade, teto = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    c, g, f = comprar(contas()[char], item, quantidade, teto)
    print(f"{char}: comprados {c}, gastos {g}, faltam {f}")
