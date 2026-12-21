"""Imbuements powerful, 20h, com 100% de chance. Só preenche slot vazio (renova quando acaba).

Uso: python imbuir.py <CHAR> [...]
"""
from __future__ import annotations

import json
import sys
import time
from typing import Any, Callable, Iterable, Mapping, Sequence

from cdp import Pagina
import comprar as comprar_mod
from comprar import comprar
from explorar import contas
from motor import imbuements as _imbu_motor
from motor import inventario as _inv
from retirar import fechar_janelas

# (slot, imbuement): crítico e vampirismo na arma, mana leech no helmet. ED e MS não usam vampirismo.
PLANO: list[tuple[str, str]] = [("weapon#0", "Strike"), ("weapon#1", "Vampirism"), ("helmet#0", "Void")]

CRITICO: tuple[str, str] = ("weapon#0", "Strike")   # dono: crítico é prioridade em TODAS as classes, em qualquer caçada
RECUSADOS: set[tuple[str, str]] = set()              # (char, imbuement) que a arma não aceita, visto na própria janela


def com_critico(plano: Iterable[Sequence[str]]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = [CRITICO]
    for x in plano:
        t = (x[0], x[1])
        if t != CRITICO:
            out.append(t)
    return out


def plano(char: str) -> list[tuple[str, str]]:
    return [(s, l) for s, l in PLANO if not (char in ("ED", "MS") and l == "Vampirism")]


# O jogo abre um diálogo "Imbuir <item>?" depois do botão principal.
CONFIRMAR = r"""(() => { const b = [...document.querySelectorAll('button')].find(e => e.innerText.trim() === 'Imbuir'
  && !e.classList.contains('imbue-apply') && e.getBoundingClientRect().width); if (!b) return false; b.click(); return true; })()"""
CANCELAR = CONFIRMAR.replace("=== 'Imbuir'", "=== 'Cancelar'")
TAXA_MAXIMA = 250_000            # 200.000 da imbuição + 50.000 da proteção
TETO_POR_MATERIAL = 2_000_000    # trava contra oferta fora da curva (dono, 14/12; 15/12: 15 bloody pincers a 111k passavam de 1,5M)

SLOT = """document.querySelector('.imbue-slot[data-focus-key="equipment:%s"]')"""
MATERIAIS = r"""[...document.querySelectorAll('.imbue-dock-material')].map(m => {
  const [tem, pede] = m.innerText.trim().split('/').map(t => +t.replace(/\D/g, ''));
  return {nome: m.getAttribute('aria-label').split(':')[0], tem, pede}; })"""


LOG: Callable[[str], None] = print                     # o bot troca pelo registro dele


def clicar_texto(p: Pagina, seletor: str, texto: str) -> bool:
    return bool(p.js("""(() => { const b = [...document.querySelectorAll(%s)].find(e =>
      (e.querySelector('.imbue-offer-name')?.innerText || e.innerText).trim() === %s);
      if (!b) return false; b.click(); return true; })()""" % (json.dumps(seletor), json.dumps(texto))))


def abrir(p: Pagina) -> None:
    p.js(CANCELAR)                  # diálogo esquecido de uma tentativa anterior
    fechar_janelas(p)
    p.js("document.querySelector('#imbue-close')?.click()")
    time.sleep(1)
    p.js("document.querySelector('.hud-city-action.hud-imbue').click()")
    time.sleep(2)
    # A janela reabre no último slot; volta à lista para ela se atualizar.
    p.js("(() => { const b = document.querySelector('.imbue-back'); if (b && b.getBoundingClientRect().width) b.click(); })()")
    time.sleep(1)


def selecionar(p: Pagina, slot: str, linha: str) -> str:
    """Abre o slot e escolhe o imbuement.

    Devolve:
    - "ok": pronto para verificar materiais e aplicar;
    - "ocupado": slot já tem imbuement ativo ou não existe no equipamento;
    - "recusado": o item atual não aceita essa linha de imbuement.
    """
    abrir(p)
    vazio = p.js(f"(() => {{ const s = {SLOT % slot}; return s ? /Vazio/.test(s.innerText) : null }})()")
    if vazio is None and not p.js("!!document.querySelector('.imbue-slot')"):
        raise RuntimeError("a janela de imbuements não mostrou os itens")    # não ler não é o mesmo que não ter slot
    if not vazio:
        return "ocupado"
    p.js(f"{SLOT % slot}.click()")
    time.sleep(1.5)
    clicar_texto(p, ".imbue-tier-tab", "Powerful")
    time.sleep(1)
    if not clicar_texto(p, ".imbue-line", linha):
        LOG(f"{linha} não é aceito em {slot} por este item")
        return "recusado"
    time.sleep(1.5)
    return "ok"


def aplicar(p: Pagina, linha: str, slot: str) -> str:
    p.js("""(() => { const d = document.querySelector('.imbue-duration select');
      d.value = '1'; d.dispatchEvent(new Event('change', {bubbles: true})); })()""")
    time.sleep(0.5)
    p.js("(() => { const c = document.querySelector('.imbue-protect input'); if (!c.checked) c.click(); })()")
    time.sleep(1)
    estado = p.js("""(() => ({risco: document.querySelector('.imbue-dock-risk').innerText,
      botao: document.querySelector('.imbue-apply').innerText,
      travado: document.querySelector('.imbue-apply').disabled}))()""")
    taxa = int("".join(c for c in estado["botao"] if c.isdigit()) or 0)
    if estado["travado"] or "100%" not in estado["risco"] or not 0 < taxa <= TAXA_MAXIMA:
        return f"não aplicado: {estado}"
    p.js("document.querySelector('.imbue-apply').click()")
    time.sleep(1.5)
    if not p.js(CONFIRMAR):
        return "não aplicado: a confirmação não apareceu"
    time.sleep(3)
    texto = p.js("document.querySelector('.imbue-dock')?.innerText || ''")
    if "restantes" not in texto:
        return "não aplicado: a janela não mostra horas restantes"
    return f"{linha} aplicado e conferido"


PAINEL_IMBUEMENTS = r"""[...document.querySelectorAll('.inventory-imbuement')].map(l => ({
  item: l.querySelector('.inventory-imbuement-source')?.getAttribute('aria-label') || '',
  slots: [...l.querySelectorAll('.inventory-imbuement-slot')].map(b => b.getAttribute('aria-label') || '')}))"""


def faltando_no_painel(
    painel: Sequence[Mapping[str, Any]] | None,
    plano: Sequence[Sequence[str]],
    arma: str | None,
) -> list[str] | None:
    """O que o plano pede e o painel do inventário não mostra. None = não consegui ler o painel."""
    return _imbu_motor.faltando_no_painel(painel, plano, arma)


def imbuir(char: str, p: Pagina, arma: str | None = None) -> bool:
    itens_painel = _inv.ler_imbuement_equipados(p)
    arma_ref = arma or next((n for n in itens_painel if any(w in n.lower() for w in ("rod", "wand", "staff", "limb", "blade", "sword", "bow", "crossbow", "axe", "club", "chopper", "slayer", "hammer"))), None)
    ignoradas = _imbu_motor.protecoes_ignoradas()
    teto_prot_total, teto_prot_material = _imbu_motor.limites_protecao()
    for slot, linha in plano(char):
        if linha in ignoradas:
            LOG(f"{char}: {linha}: proteção ignorada por custo (config)")
            continue
        item_ref = arma_ref if slot.startswith("weapon") else slot.split("#")[0]
        if _imbu_motor.esta_recusado(char, item_ref, linha, RECUSADOS):
            continue
        status = selecionar(p, slot, linha)
        if status == "recusado":
            RECUSADOS.add((char, linha))
            _imbu_motor.registrar_recusa(char, item_ref, linha)
            LOG(f"{char}: {linha}: item ({item_ref or slot}) não aceita; anotado para não tentar de novo")
            continue
        if status != "ok":
            LOG(f"{char}: {linha}: slot já ocupado ou inexistente")
            continue
        RECUSADOS.discard((char, linha))
        _imbu_motor.limpar_recusa(char, item_ref, linha)
        faltando = [m for m in p.js(MATERIAIS) if m["tem"] < m["pede"]]
        if faltando:
            p.js("document.querySelector('#imbue-close')?.click()")
            time.sleep(1)
            eh_protecao = linha in _imbu_motor.LINHAS_PROTECAO
            if eh_protecao:
                custo_mats = 0
                motivo_aborto = ""
                for m in faltando:
                    qtd = m["pede"] - m["tem"]
                    custo_item, menor_unit = comprar_mod.cotar_item(p, m["nome"], qtd)
                    if custo_item is None:
                        motivo_aborto = f"sem oferta suficiente de {m['nome']} ({qtd}x)"
                        break
                    if custo_item > teto_prot_material:
                        motivo_aborto = f"{m['nome']} {qtd}x = {custo_item:,} gp (unit {menor_unit:,}) > teto material {teto_prot_material:,} gp"
                        break
                    custo_mats += custo_item
                if not motivo_aborto and custo_mats + TAXA_MAXIMA > teto_prot_total:
                    motivo_aborto = f"custo total {custo_mats + TAXA_MAXIMA:,} gp > teto proteção {teto_prot_total:,} gp"
                if motivo_aborto:
                    fechar_janelas(p)
                    LOG(f"{char}: {linha} ignorado antes de comprar: {motivo_aborto}")
                    continue
            teto_compra = teto_prot_material if eh_protecao else TETO_POR_MATERIAL
            for m in faltando:
                qtd = m["pede"] - m["tem"]
                c, g, f = comprar(p, m["nome"], qtd, None, teto_compra)
                LOG(f"{char}: {m['nome']}: comprados {c}, gastos {g}, faltam {f}")
                if f:
                    return False
            selecionar(p, slot, linha)
        resultado = aplicar(p, linha, slot)
        LOG(f"{char}: {resultado}")
        if resultado.startswith("não aplicado"):
            return False
    p.js("document.querySelector('#imbue-close')?.click()")
    return True


if __name__ == "__main__":
    abas = contas()
    for c in sys.argv[1:]:
        if not imbuir(c, abas[c]):
            sys.exit(f"{c}: parei para conferir.")
