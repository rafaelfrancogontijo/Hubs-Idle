"""Imbuements powerful, 20h, com 100% de chance. Só preenche slot vazio (renova quando acaba).

Uso: python imbuir.py <CHAR> [...]
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

import ajustes
import arquivo_seguro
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
DETALHE: dict[tuple[str, str], tuple[str, int]] = {} # (slot, linha) -> (nível, horas) da escolha do dono; sem isso: Powerful 20h
OCUPADOS: dict[tuple[str, str], tuple] = {}           # (char, imbuement) sem espaço livre -> como o painel estava; avisa, não trava


def retrato(painel) -> tuple:
    """Item e o que há em cada espaço, sem o tempo que resta: muda quando um imbuement acaba ou a peça é trocada."""
    return tuple((i.get("item", ""), tuple(str(s).split("resta")[0] for s in i.get("slots", []))) for i in painel or [])


def ainda_ocupado(char: str, linha: str, painel) -> bool:
    """O espaço continua como quando não deu para imbuir. Mudou (o outro acabou): esquece e tenta de novo."""
    if (char, linha) in OCUPADOS and OCUPADOS[(char, linha)] != retrato(painel):
        del OCUPADOS[(char, linha)]
    return (char, linha) in OCUPADOS
DO_DONO = False                                      # o plano veio da janela do Hub: vale como está
EQUIPAMENTOS = Path(__file__).parent / "conhecimento" / "equipamentos.json"
LER_EQUIPAMENTOS = r"""[...document.querySelectorAll('.imbue-item')].map(i => ({
  nome: i.querySelector('.imbue-item-info strong')?.textContent.trim() || '',
  slots: [...i.querySelectorAll('.imbue-slot')].map(b => ({chave: b.dataset.focusKey || '', texto: b.title || ''}))}))"""


def com_critico(plano: Iterable[Sequence[str]]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = [CRITICO]
    for x in plano:
        t = (x[0], x[1])
        if t != CRITICO:
            out.append(t)
    return out


def anotar_equipamentos(char: str, p: Pagina) -> list[dict]:
    """Com a janela de imbuement aberta: guarda o que o char está usando e aceita imbuement, para a tela do Hub."""
    lidos = []
    for item in p.js(LER_EQUIPAMENTOS) or []:
        slots = [{"slot": s["chave"].split(":", 1)[1], "texto": s["texto"]} for s in item.get("slots", [])
                 if s.get("chave", "").startswith("equipment:")]
        if item.get("nome") and slots:
            lidos.append({"nome": item["nome"], "slots": slots})
    if lidos:
        with arquivo_seguro.travado(EQUIPAMENTOS):
            dados = arquivo_seguro.ler(EQUIPAMENTOS, {})
            dados.setdefault("chars", {})[char] = lidos
            dados.setdefault("lido", {})[char] = int(time.time())
            arquivo_seguro.gravar(EQUIPAMENTOS, dados)
    return lidos


def ler_equipamentos(char: str, p: Pagina) -> list[dict]:
    """Abre a janela de imbuement só para olhar (na cidade) e fecha."""
    abrir(p)
    try:
        return anotar_equipamentos(char, p)
    finally:
        p.js("document.querySelector('#imbue-close')?.click()")


def plano(char: str) -> list[tuple[str, str]]:
    if DO_DONO:
        return list(PLANO)
    return [(s, l) for s, l in PLANO if not (char in ("ED", "MS") and l == "Vampirism")]


# O jogo abre um diálogo "Imbuir <item>?" depois do botão principal.
CONFIRMAR = r"""(() => { const b = [...document.querySelectorAll('button')].find(e => e.innerText.trim() === 'Imbuir'
  && !e.classList.contains('imbue-apply') && e.getBoundingClientRect().width); if (!b) return false; b.click(); return true; })()"""
CANCELAR = CONFIRMAR.replace("=== 'Imbuir'", "=== 'Cancelar'")
TAXA_MAXIMA = 250_000            # 200.000 da imbuição + 50.000 da proteção
TETO_POR_MATERIAL = ajustes.numero("teto_por_material", 2_000_000)    # trava contra oferta fora da curva (dono, 14/12; 15/12: 15 bloody pincers a 111k passavam de 1,5M)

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


def selecionar(p: Pagina, slot: str, linha: str, nivel: str = "Powerful") -> str:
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
    clicar_texto(p, ".imbue-tier-tab", nivel)
    time.sleep(1)
    if not clicar_texto(p, ".imbue-line", linha):
        LOG(f"{linha} não é aceito em {slot} por este item")
        return "recusado"
    time.sleep(1.5)
    return "ok"


def aplicar(p: Pagina, linha: str, slot: str, horas: int = 20) -> str:
    vezes = p.js("""((quero) => { const d = document.querySelector('.imbue-duration select');
      const v = [...d.options].map(o => +o.value).filter(x => x <= quero).sort((a, b) => b - a)[0] || +d.options[0].value;
      d.value = String(v); d.dispatchEvent(new Event('change', {bubbles: true})); return v; })(%d)""" % max(1, horas // 20)) or 1
    if vezes * 20 != horas:
        LOG(f"{linha}: o jogo não deu {horas}h aqui; usei {vezes * 20}h")
    time.sleep(0.5)
    p.js("(() => { const c = document.querySelector('.imbue-protect input'); if (!c.checked) c.click(); })()")
    time.sleep(1)
    estado = p.js("""(() => ({risco: document.querySelector('.imbue-dock-risk').innerText,
      botao: document.querySelector('.imbue-apply').innerText,
      travado: document.querySelector('.imbue-apply').disabled}))()""")
    taxa = int("".join(c for c in estado["botao"] if c.isdigit()) or 0)
    if estado["travado"] or "100%" not in estado["risco"] or not 0 < taxa <= TAXA_MAXIMA * vezes:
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


TROCAS = Path(__file__).parent / "conhecimento" / "imbu_trocar.json"   # trocas que o dono autorizou, uma vez cada
CONFIRMA_TIRAR = r"""(() => { const b = [...document.querySelectorAll('button')].find(e => !e.classList.contains('imbue-remove')
  && ['Remover', 'Remove'].includes(e.innerText.trim()) && e.getBoundingClientRect().width); if (!b) return false; b.click(); return true; })()"""


def tirar_autorizado(char: str, p: Pagina, slot: str, linha: str, item: str | None) -> bool:
    """Espaço ocupado e o dono mandou trocar: tira o antigo (custa gold, sem volta). Só o item, o espaço e o tipo anotados."""
    pedidos = arquivo_seguro.ler(TROCAS, [])
    for t in pedidos:
        if (t["char"], t["slot"], t["entra"]) != (char, slot, linha) or t["item"].lower() != (item or "").lower():
            continue
        abrir(p)
        if not p.js(f"(() => {{ const s = {SLOT % slot}; if (!s || !(s.title + s.innerText).includes({json.dumps(t['sai'])})) return false; s.click(); return true }})()"):
            return False
        time.sleep(1.5)
        ok = p.js("(() => { const b = document.querySelector('.imbue-remove'); if (!b || b.disabled || "
                  "!document.querySelector('.imbue-dock')?.innerText.includes(%s)) return false; b.click(); return true })()" % json.dumps(t["sai"]))
        time.sleep(1)
        if not ok or not p.js(CONFIRMA_TIRAR):
            LOG(f"AVISO: {char}: não consegui tirar {t['sai']} da {item}")
            return False
        time.sleep(2)
        abrir(p)
        if not p.js(f"(() => {{ const s = {SLOT % slot}; return s ? /Vazio/.test(s.innerText) : false }})()"):
            LOG(f"AVISO: {char}: pedi para tirar {t['sai']} da {item}, mas o espaço não esvaziou")
            return False
        LOG(f"{char}: tirei {t['sai']} da {item} (troca pedida pelo dono) para pôr {linha}")
        arquivo_seguro.gravar(TROCAS, [x for x in pedidos if x is not t])
        return True
    return False


def imbuir(char: str, p: Pagina, arma: str | None = None) -> bool:
    import pendencias
    if not pendencias.gasto_liberado(f"imbuement:{char}", f"Fazer os imbuements do {char}? Custa gold (taxa e material)."):
        LOG(f"{char}: imbuements esperando o seu OK")
        return False
    itens_painel = _inv.ler_imbuement_equipados(p)
    arma_ref = arma or next((n for n in itens_painel if any(w in n.lower() for w in ("rod", "wand", "staff", "limb", "blade", "sword", "bow", "crossbow", "axe", "club", "chopper", "slayer", "hammer"))), None)
    ignoradas = set() if DO_DONO else _imbu_motor.protecoes_ignoradas()
    teto_prot_total, teto_prot_material = _imbu_motor.limites_protecao()
    for slot, linha in plano(char):
        if linha in ignoradas:
            LOG(f"{char}: {linha}: proteção ignorada por custo (config)")
            continue
        item_ref = arma_ref if slot.startswith("weapon") else slot.split("#")[0]
        if _imbu_motor.esta_recusado(char, item_ref, linha, RECUSADOS):
            continue
        nivel, horas = DETALHE.get((slot, linha), ("Powerful", 20))
        status = selecionar(p, slot, linha, nivel)
        anotar_equipamentos(char, p)
        if status == "ocupado" and tirar_autorizado(char, p, slot, linha, item_ref):
            status = selecionar(p, slot, linha, nivel)
            anotar_equipamentos(char, p)
        if status == "recusado":
            RECUSADOS.add((char, linha))
            _imbu_motor.registrar_recusa(char, item_ref, linha)
            LOG(f"{char}: {linha}: item ({item_ref or slot}) não aceita; anotado para não tentar de novo")
            continue
        if status != "ok":
            LOG(f"{char}: {linha}: slot já ocupado ou inexistente")
            if DO_DONO:                  # o bot não remove imbuement (custa gold): não trava a caçada por isso
                OCUPADOS[(char, linha)] = retrato(p.js(PAINEL_IMBUEMENTS))
                LOG(f"{char}: {linha}: espaço {slot} ocupado ou inexistente; troque à mão no jogo se quiser")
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
            selecionar(p, slot, linha, nivel)
        resultado = aplicar(p, linha, slot, horas)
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
