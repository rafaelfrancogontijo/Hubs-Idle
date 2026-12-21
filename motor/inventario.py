"""Leitura e conferência robusta de inventário (Bolsa, Paperdoll, Mochila e painel de Imbuements).

Corrige falsos negativos causados por:
- overlays/context-menus bloqueando tooltips;
- aba em segundo plano ainda redesenhando após fechar modais;
- slot com <canvas> que devolveu nome vazio na primeira tentativa;
- validação cruzada de arma/equipamento pelo painel .inventory-imbuement-source (sem hover).
"""
from __future__ import annotations

import json
import time
from typing import Any, Mapping, Sequence

from cdp import Pagina

FECHAR_OVERLAYS_LEVE = r"""(() => {
  document.querySelectorAll('.context-backdrop').forEach(e => e.click());
  for (const el of document.querySelectorAll('.context-menu, .item-tooltip')) {
    if (el.classList.contains('context-menu')) el.remove?.();
  }
})()"""

IMBUEMENT_EQUIPADOS = r"""[...document.querySelectorAll('.inventory-imbuement-source')]
  .map(e => (e.getAttribute('aria-label') || e.getAttribute('title') || '').trim())
  .filter(Boolean)"""

CONTAR_SLOTS_VISIVEIS = r"""((seletor) => {
  const inv = document.querySelector('.inventory-window');
  const invOk = !!(inv && inv.getBoundingClientRect().width > 0);
  const slots = [...document.querySelectorAll(seletor)];
  const visiveis = slots.filter(s => {
    const r = s.getBoundingClientRect(), c = s.querySelector('canvas');
    return !!(c && r.width > 0 && r.height > 0);
  }).length;
  return {invOk, visiveis};
})(%s)"""

_LER_SLOTS_JS = r"""(async (seletor, esperaMs, completo, comIcone) => {
  const pausa = () => new Promise(r => {
    const c = new MessageChannel();
    c.port1.onmessage = r;
    c.port2.postMessage(0);
  });
  const figura = async (c) => {
    const u = (c.style.backgroundImage.match(/url\("(.+)"\)/) || [])[1];
    if (!u) return '';
    const bl = await (await fetch(u)).blob();
    return await new Promise(r => {
      const f = new FileReader();
      f.onload = () => r(String(f.result || ''));
      f.readAsDataURL(bl);
    });
  };
  document.querySelectorAll('.context-backdrop').forEach(e => e.click());
  const dica = () => [...document.querySelectorAll('.item-tooltip:not(.creature-tooltip):not(.monster-tooltip)')]
    .filter(e => e.getBoundingClientRect().width > 0)
    .map(e => (e.innerText || '').trim())
    .filter(Boolean)
    .pop() || '';
  const saida = [];
  for (const s of document.querySelectorAll(seletor)) {
    const r = s.getBoundingClientRect(), alvo = s.querySelector('canvas');
    if (!alvo || r.width <= 0 || r.height <= 0) continue;
    const o = {bubbles: true, clientX: r.x + r.width / 2, clientY: r.y + r.height / 2, pointerType: 'mouse'};
    for (const t of ['pointerover', 'pointerenter', 'mouseover', 'mouseenter', 'mousemove']) {
      alvo.dispatchEvent(new (t.startsWith('pointer') ? PointerEvent : MouseEvent)(t, o));
    }
    let nome = '';
    const fim = performance.now() + esperaMs;
    while (performance.now() < fim && !(nome = dica())) await pausa();
    const barra = s.querySelector('.slot-duration');
    const qtdTxt = (s.querySelector('.slot-count')?.innerText || '').replace(/\D/g, '');
    const item = {
      usado: !!barra && !barra.hidden,
      nome: completo ? nome : nome.split('\n')[0].trim(),
      qtd: +(qtdTxt || 1),
    };
    if (comIcone) item.icone = await figura(alvo);
    saida.push(item);
    for (const t of ['pointerout', 'pointerleave', 'mouseout', 'mouseleave']) {
      alvo.dispatchEvent(new (t.startsWith('pointer') ? PointerEvent : MouseEvent)(t, o));
    }
    const fimOut = performance.now() + 150;
    while (performance.now() < fimOut && dica()) await pausa();
  }
  return saida;
})(%s, %d, %s, %s)"""


def _garantir_inventario_visivel(pagina: Pagina, timeout_s: float = 2.5) -> bool:
    fim = time.monotonic() + timeout_s
    while time.monotonic() < fim:
        info = pagina.js(CONTAR_SLOTS_VISIVEIS % json.dumps(".inventory-paperdoll .slot"))
        if isinstance(info, dict) and info.get("invOk"):
            return True
        time.sleep(0.2)
    return False


def _chamar_bring_to_front(pagina: Pagina) -> None:
    try:
        pagina.chamar("Page.bringToFront")
        time.sleep(0.15)
    except Exception:
        pass


def ler_imbuement_equipados(pagina: Pagina) -> list[str]:
    """Lê os nomes dos itens equipados visíveis no painel de imbuements (0ms, sem hover)."""
    res = pagina.js(IMBUEMENT_EQUIPADOS)
    if not isinstance(res, list):
        return []
    return [str(x).strip() for x in res if str(x).strip()]


def ler_slots(
    pagina: Pagina,
    seletor: str,
    tentativas: int = 3,
    acordar_no_retry: bool = True,
    nome_completo: bool = False,
    com_icone: bool = False,
) -> list[dict[str, Any]]:
    """Lê todos os slots preenchidos de um contêiner com retry e verificação de completude."""
    _garantir_inventario_visivel(pagina)
    ultimo: list[dict[str, Any]] = []
    for tentativa in range(max(1, tentativas)):
        if tentativa > 0:
            pagina.js(FECHAR_OVERLAYS_LEVE)
            if acordar_no_retry:
                _chamar_bring_to_front(pagina)
            time.sleep(0.25)
        espera_ms = 450 if tentativa == 0 else 750
        estado_slots = pagina.js(CONTAR_SLOTS_VISIVEIS % json.dumps(seletor))
        esperados = int(estado_slots.get("visiveis", 0)) if isinstance(estado_slots, dict) else 0
        lidos = pagina.js(
            _LER_SLOTS_JS
            % (
                json.dumps(seletor),
                espera_ms,
                "true" if nome_completo else "false",
                "true" if com_icone else "false",
            )
        )
        if not isinstance(lidos, list):
            lidos = []
        ultimo = [dict(item) for item in lidos if isinstance(item, dict)]
        incompleto = any(not (i.get("nome") or "").strip() for i in ultimo)
        faltando = esperados > 0 and len(ultimo) < esperados
        if not incompleto and not faltando and (esperados == 0 or ultimo):
            return ultimo
    return ultimo


def ler_bolsa(pagina: Pagina) -> list[dict[str, Any]]:
    return ler_slots(pagina, ".inventory-satchel .slot")


def ler_mochila(pagina: Pagina) -> list[dict[str, Any]]:
    return ler_slots(pagina, ".inventory-backpack .slot")


def ler_equipados(pagina: Pagina) -> list[dict[str, Any]]:
    """Lê paperdoll por hover e cruza com .inventory-imbuement-source para nunca perder arma/escudo/elmo."""
    slots = ler_slots(pagina, ".inventory-paperdoll .slot")
    presentes = {(i.get("nome") or "").strip().lower() for i in slots if (i.get("nome") or "").strip()}
    for nome in ler_imbuement_equipados(pagina):
        if nome.lower() not in presentes:
            slots.append({"usado": False, "nome": nome, "qtd": 1})
            presentes.add(nome.lower())
    return slots


def nomes_equipados_validos(itens: Sequence[Mapping[str, Any]]) -> set[str]:
    """Extrai nomes não vazios em minúsculas (nunca inclui '' quando algum slot falha)."""
    return {
        str(item.get("nome") or "").strip().lower()
        for item in itens
        if str(item.get("nome") or "").strip()
    }


def esta_equipado(pagina: Pagina, nome: str) -> bool:
    """Confere rapidamente se o item está equipado (painel de imbuement primeiro, depois paperdoll)."""
    alvo = nome.strip().lower()
    if not alvo:
        return False
    painel = [n.lower() for n in ler_imbuement_equipados(pagina)]
    if alvo in painel:
        return True
    return alvo in nomes_equipados_validos(ler_equipados(pagina))


# ---------- cópias da mesma arma: tier de forja e Strike guardado (dono, 18/12) ----------
EQUIPAR_SLOT_BOLSA = r"""(async (n) => {
  const pausa = () => new Promise(r => { const fim = performance.now() + 120, c = new MessageChannel(); c.port1.onmessage = () => performance.now() < fim ? c.port2.postMessage(0) : r(); c.port2.postMessage(0); });
  const slots = [...document.querySelectorAll('.inventory-satchel .slot')].filter(s => { const r = s.getBoundingClientRect(); return s.querySelector('canvas') && r.width > 0 && r.height > 0; });
  const s = slots[n]; if (!s) return 'não achei';
  const r = s.getBoundingClientRect();
  s.querySelector('canvas').dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, cancelable: true, button: 2, clientX: r.x + r.width / 2, clientY: r.y + r.height / 2})); await pausa();
  const b = [...(document.querySelector('.context-menu')?.querySelectorAll('button') || [])].find(b => b.innerText.trim() === 'Equipar');
  if (!b) { document.body.click(); return 'sem Equipar'; }
  b.click(); return 'ok'; })(%d)"""


def ler_bolsa_completa(pagina: Pagina) -> list[dict[str, Any]]:
    """Bolsa com o texto inteiro da descrição (tier, imbuements), na mesma ordem do EQUIPAR_SLOT_BOLSA."""
    return ler_slots(pagina, ".inventory-satchel .slot", nome_completo=True)


def ler_equipados_completo(pagina: Pagina) -> list[dict[str, Any]]:
    return ler_slots(pagina, ".inventory-paperdoll .slot", nome_completo=True)


def tier_e_strike(descricao: str) -> tuple[int, int]:
    """(tier de forja, horas de Strike) lidos da descrição do item; sem a linha, 0."""
    import re
    t = re.search(r"tier\D{0,3}(\d+)", descricao, re.I)
    s = re.search(r"strike\s*\((\d+)\s*h", descricao, re.I)
    return (int(t.group(1)) if t else 0, int(s.group(1)) if s else 0)


def escolher_copia(vestida: tuple[int, int], copias: Sequence[tuple[int, int]]) -> int | None:
    """Qual cópia da Bolsa vestir (índice), ou None para ficar com a equipada (que está sem Strike).

    1) Há cópia com Strike: a de maior tier entre elas (depois, mais horas).
    2) Nenhuma tem Strike: a de maior tier, só se for maior que a equipada (imbuir a melhor)."""
    com = [(t, h, i) for i, (t, h) in enumerate(copias) if h > 0]
    if com:
        return max(com)[2]
    if not copias:
        return None
    t, i = max((t, i) for i, (t, _) in enumerate(copias))
    return i if t > vestida[0] else None
