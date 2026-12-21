"""Configuração do Magic Shield (Utamo Vita) e controle de Strong Haste nos conjuntos do Huntera.

Nos bosses / locais com hitkill:
- Usa a condição nativa `Você Magic shield menor ou igual a 100 %` (`attribute: "shield"`),
  que recasta sempre que o escudo (~4.550) não está cheio (Utamo 100% do tempo em boss) (CD 14s, 50 de mana): a 60% um golpe de ~2.400 furava o escudo (dono, 18/12).
- Em conjuntos de luta de boss (`desligar_haste=True`), desliga `Strong Haste` para que
  não dispute o cooldown de 2s de suporte com `Magic Shield`.
"""
from __future__ import annotations

import json
import time
from typing import Any, Callable

import conjunto as k
from cdp import Pagina

LIMPAR_CONDICOES = (
    "(() => { for (let i = 0; i < 6; i++) {"
    " const b = [...document.querySelectorAll('.action-condition-list button')].find(b => b.innerText.trim() === '×');"
    " if (!b) break; b.click(); } })()"
)
NOVA_CONDICAO = (
    "(() => { const b = document.querySelector('.action-add-condition');"
    " if (!b) return false; b.click(); return true; })()"
)

CONDICOES = r"""[...document.querySelectorAll('.action-condition-list > *')].map(l =>
  [...l.querySelectorAll('select,input')]
    .map(e => e.tagName === 'SELECT'
      ? (e.hidden ? '' : e.options[e.selectedIndex]?.text)
      : e.type === 'checkbox'
        ? (e.checked ? '%' : '')
        : e.value)
    .filter(Boolean).join(' ')
).filter(Boolean)"""

PREENCHER_CONDICAO = r"""((attr, alvo) => {
  const l = document.querySelector('.action-condition-row');
  if (!l) return false;
  const por = (sel, v) => {
    const s = l.querySelector(sel);
    if (!s) return;
    s.value = v;
    s.dispatchEvent(new Event('change', {bubbles: true}));
  };
  por('.condition-subject', 'player');
  por('.condition-attribute', attr);
  por('.condition-operator', '<=');
  const c = l.querySelector('.condition-percent input');
  if (c && !c.checked) c.click();
  const valor = () => +l.querySelector('.condition-value').value;
  for (let i = 0; i < 200 && valor() !== alvo; i++) {
    l.querySelector(valor() < alvo ? '.condition-step-up' : '.condition-step-down')?.click();
  }
  return valor() === alvo && l.querySelector('.condition-attribute')?.value === attr;
})(%s, %d)"""

NA_CACADA_SEGURA = ["Você HP menor ou igual a 90 %"]
NOS_BOSSES_SHIELD = ["Você Magic shield menor ou igual a 100 %"]


def atributo_e_condicao(modo_boss: bool, limite: int | None = None) -> tuple[str, int, list[str]]:
    """Devolve (attribute_dom, valor_percentual, texto_esperado)."""
    if modo_boss:
        # Trava (dono, 18/12): em conjunto que bate em boss, Utamo 100% do tempo: renova a cada recarga (<= 100%; o passo do jogo não chega a 99).
        alvo = max(100, 100 if limite is None else limite)
        return "shield", alvo, [f"Você Magic shield menor ou igual a {alvo} %"]
    alvo = 90 if limite is None else limite
    return "health", alvo, [f"Você HP menor ou igual a {alvo} %"]


def casas_do_escudo(p: Pagina) -> list[tuple[int, str]]:
    grade: list[str] = list(k.grade(p) or [])
    return [(i, n) for i, n in enumerate(grade) if "magic shield" in n.lower()]


def casas_do_haste(p: Pagina) -> list[tuple[int, str]]:
    grade: list[str] = list(k.grade(p) or [])
    return [(i, n) for i, n in enumerate(grade) if "haste" in n.lower()]


def ler(p: Pagina, conjunto_nome: str) -> list[dict[str, Any]]:
    """Lê configuração atual dos slots de Magic Shield de um conjunto."""
    k.fechar(p)
    k.abrir(p, conjunto_nome)
    saida: list[dict[str, Any]] = []
    for i, _ in casas_do_escudo(p):
        k.abrir_slot(p, i)
        r: dict[str, Any] = dict(k.regra(p) or {})
        conds = p.js(CONDICOES)
        saida.append({
            "casa": i,
            "ligada": bool(r.get("ligada")),
            "condicoes": list(conds) if isinstance(conds, list) else [],
        })
        p.js("document.querySelector('.action-close')?.click()")
        time.sleep(0.35)
    k.fechar(p)
    return saida


def configurar_escudo(
    p: Pagina,
    conjunto_nome: str,
    modo_boss: bool = True,
    limite: int | None = None,
    desligar_haste: bool = False,
    ao_salvar: Callable[[Pagina, str], None] | None = None,
) -> bool:
    """Garante Magic Shield (e estado de Haste) no conjunto e relê para confirmar."""
    attr, alvo, quero = atributo_e_condicao(modo_boss, limite)
    antes = ler(p, conjunto_nome)
    escudo_ok = bool(antes) and all(x["ligada"] and x["condicoes"] == quero for x in antes)

    haste_ok = True
    if desligar_haste:
        k.abrir(p, conjunto_nome)
        haste_casas = casas_do_haste(p)
        haste_ok = all("(desligada)" in titulo.lower() for _, titulo in haste_casas)
        k.fechar(p)

    if escudo_ok and haste_ok:
        return True

    k.abrir(p, conjunto_nome)
    casas_ms = casas_do_escudo(p)
    if not casas_ms:
        k.fechar(p)
        return False

    if not escudo_ok:
        for i, _ in casas_ms:
            k.abrir_slot(p, i)
            k.ligar(p, True)
            p.js(LIMPAR_CONDICOES)
            time.sleep(0.35)
            p.js(NOVA_CONDICAO)
            time.sleep(0.35)
            ok_pre = p.js(PREENCHER_CONDICAO % (json.dumps(attr), alvo))
            time.sleep(0.35)
            k.confirmar_slot(p)
            if not ok_pre:
                k.fechar(p)
                return False

    if desligar_haste and not haste_ok:
        for i, titulo in casas_do_haste(p):
            if "(desligada)" in titulo.lower():
                continue
            k.abrir_slot(p, i)
            k.ligar(p, False)
            k.confirmar_slot(p)

    salvou = bool(k.gravar(p, conjunto_nome))
    k.fechar(p)
    if not salvou:
        return False

    depois = ler(p, conjunto_nome)
    ok_final = bool(depois) and all(x["ligada"] and x["condicoes"] == quero for x in depois)
    if ok_final and ao_salvar is not None:
        ao_salvar(p, conjunto_nome)
    return ok_final
