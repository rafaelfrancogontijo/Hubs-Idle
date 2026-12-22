"""O que o bot aprende em cada boss: lutas, drops, loot possível, figura animada e as estrelas escolhidas pelo dono.

Arquivos (em conhecimento/):
  lutas_bosses.json  {boss: {"lutas", "saques", "saques_estrela", "itens": {nome: {"vezes", "qtd", "vezes_estrela"}}}}
                     "saque" = a recompensa de um personagem numa luta (quatro por luta). A chance é vezes / saques.
  loot_bosses.json   {"bosses": {boss: [{"nome", "raridade"}]}}: o loot que o jogo mostra na tela do boss
  estrelas.json      {"escolha": {boss: {"estrelas": 1-3, "chars": [...]}}, "opcoes": {boss: [textos com o custo]}}
"""
from __future__ import annotations

import base64
import json
import re
import time
from pathlib import Path

import arquivo_seguro

CON = Path(__file__).parent / "conhecimento"
LUTAS = CON / "lutas_bosses.json"
LOOT = CON / "loot_bosses.json"
ESTRELAS = CON / "estrelas.json"
ANIMADAS = CON / "figuras_animadas"


def slug(nome):
    return re.sub(r"[^a-z0-9]+", "_", nome.lower()).strip("_")


def chave(nome):
    """"Grand Master Oberon" e o id "grandMasterOberon" do jogo viram a mesma coisa."""
    return re.sub(r"[^a-z0-9]", "", nome.lower())


# ---------- lutas e drops ----------

def somar_luta(dados, boss, saques, com_estrela=()):
    """NOVO dicionário com uma luta a mais. saques = {char: {item: quantidade}}; com_estrela = chars com estrela."""
    novo = json.loads(json.dumps(dados))
    b = novo.setdefault(boss, {"lutas": 0, "saques": 0, "saques_estrela": 0, "itens": {}})
    b["lutas"] += 1
    for c, itens in saques.items():
        estrela = c in com_estrela
        b["saques"] += 1
        b["saques_estrela"] += estrela
        for nome, qtd in itens.items():
            i = b["itens"].setdefault(nome, {"vezes": 0, "qtd": 0, "vezes_estrela": 0})
            i["vezes"] += 1
            i["qtd"] += qtd
            i["vezes_estrela"] += estrela
    return novo


def chance(dados, boss, item):
    """(vezes, saques, percentual ou None quando nunca lutou)."""
    b = dados.get(boss) or {}
    vezes, saques = b.get("itens", {}).get(item, {}).get("vezes", 0), b.get("saques", 0)
    return vezes, saques, (round(100 * vezes / saques, 1) if saques else None)


def registrar_luta(boss, saques, com_estrela=(), arquivo=LUTAS):
    with arquivo_seguro.travado(arquivo):
        arquivo_seguro.gravar(arquivo, somar_luta(arquivo_seguro.ler(arquivo, {}), boss, saques, com_estrela))


# ---------- loot possível e figura do boss (lidos da tela que já está aberta) ----------

LER_LOOT = r"""(() => [...document.querySelectorAll('.adventure-boss-prize .daily-loot-cell[aria-label]')]
  .filter(e => e.getBoundingClientRect().width)
  .map(e => { const [nome, raridade] = e.getAttribute('aria-label').split(' — '); return {nome: nome.trim(), raridade: (raridade || '').trim()}; }))()"""

# Quadros do desenho grande que estiver na janela (o boss se mexendo). Não clica em nada.
QUADROS = r"""(async (seletor) => {
  const pausa = ms => new Promise(r => { const fim = performance.now() + ms, c = new MessageChannel();
    c.port1.onmessage = () => performance.now() < fim ? c.port2.postMessage(0) : r(); c.port2.postMessage(0); });
  const telas = [...document.querySelectorAll(seletor)].filter(c => c.getBoundingClientRect().width >= 24
    && !c.closest('.daily-loot-cell, .slot, .adventure-boss-prize'));
  const c = telas.sort((a, b) => b.width * b.height - a.width * a.height)[0];
  if (!c || !c.getContext('2d')) return null;
  const quadros = [];
  for (let i = 0; i < 12; i++) {
    const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
    if (d.some((v, k) => k % 4 === 3 && v)) { let s = ''; for (let k = 0; k < d.length; k += 32768) s += String.fromCharCode(...d.subarray(k, k + 32768));
      const t = btoa(s); if (!quadros.includes(t)) quadros.push(t); }
    await pausa(110);
  }
  return {largura: c.width, altura: c.height, quadros}; })(__SELETOR__)"""


def anotar_loot(pagina, boss, arquivo=LOOT):
    itens = pagina.js(LER_LOOT) or []
    if itens:
        with arquivo_seguro.travado(arquivo):
            dados = arquivo_seguro.ler(arquivo, {})
            dados.setdefault("bosses", {})[boss] = itens
            arquivo_seguro.gravar(arquivo, dados)
    return itens


def figura_animada(pagina, nome, seletor="[class*=window] canvas"):
    """Guarda conhecimento/figuras_animadas/<nome>.gif a partir do desenho na tela. Uma vez por bicho."""
    import figuras_jogo
    destino = ANIMADAS / f"{slug(nome)}.gif"
    if destino.exists():
        return True
    r = pagina.js(QUADROS.replace("__SELETOR__", json.dumps(seletor)))
    if not r or not r.get("quadros") or max(r["largura"], r["altura"]) > 256:
        return False
    quadros = [base64.b64decode(q) for q in r["quadros"]]
    ANIMADAS.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(figuras_jogo.gif(r["largura"], r["altura"], quadros, [140] * len(quadros)))
    return True


# ---------- estrelas do Bosstiary (só o que o dono escolheu) ----------

def estrelas_de(boss, chars, arquivo=ESTRELAS):
    """{char: estrelas} que o dono quer neste boss. Vazio = o bot não mexe."""
    e = arquivo_seguro.ler(arquivo, {}).get("escolha", {}).get(boss) or {}
    n = e.get("estrelas", 0)
    return {c: n for c in chars if c in e.get("chars", []) and n in (1, 2, 3)}


POR_ESTRELA = r"""((chave, valor) => { const s = [...document.querySelectorAll('.cyclopedia-window select[data-pattern-boss]')]
    .find(e => e.dataset.patternBoss.toLowerCase().replace(/[^a-z0-9]/g, '') === chave);
  if (!s) return {erro: 'não achei o boss no Bosstiary'};
  const opcoes = [...s.options].map(o => o.text.trim());
  const o = [...s.options].find(o => o.value === valor);
  if (s.disabled || !o || o.disabled) return {erro: 'o jogo não libera essa estrela', opcoes};
  if (s.value !== valor) { s.value = valor; s.dispatchEvent(new Event('change', {bubbles: true})); }
  return {opcoes}; })(%s, %s)"""
LER_ESTRELA = r"""((chave) => [...document.querySelectorAll('.cyclopedia-window select[data-pattern-boss]')]
  .find(e => e.dataset.patternBoss.toLowerCase().replace(/[^a-z0-9]/g, '') === chave)?.value ?? null)(%s)"""


LER_LIBERADAS = r"""(() => [...document.querySelectorAll('.cyclopedia-window select[data-pattern-boss]')].map(s =>
  [s.dataset.patternBoss, s.disabled ? 0 : Math.max(0, ...[...s.options].filter(o => !o.disabled).map(o => Number(o.value) || 0))]))()"""


def anotar_liberadas(pagina, char, arquivo=ESTRELAS):
    """Guarda a maior estrela que o jogo libera a este char em cada boss. Só lê; a janela do Bosstiary tem que estar aberta."""
    lido = pagina.js(LER_LIBERADAS) or []
    if lido:
        with arquivo_seguro.travado(arquivo):
            dados = arquivo_seguro.ler(arquivo, {})
            dados.setdefault("liberadas", {})[char] = {chave(b): n for b, n in lido}
            arquivo_seguro.gravar(arquivo, dados)
    return len(lido)


def liberadas_de(dados, boss, chars):
    """{char: maior estrela liberada} neste boss; 0 = o jogo não libera. dados = o estrelas.json já lido."""
    return {c: dados.get("liberadas", {}).get(c, {}).get(chave(boss), 0) for c in chars}


def por_estrela(pagina, boss, n, arquivo=ESTRELAS):
    """Põe o campo Padrão do boss em n (0 = nenhuma) e confere. A janela do Bosstiary tem que estar aberta.
    Devolve "" se ficou certo, ou o motivo."""
    r = pagina.js(POR_ESTRELA % (json.dumps(chave(boss)), json.dumps(str(n)))) or {"erro": "sem resposta da tela"}
    if r.get("opcoes"):
        with arquivo_seguro.travado(arquivo):
            dados = arquivo_seguro.ler(arquivo, {})
            dados.setdefault("opcoes", {})[boss] = r["opcoes"]
            arquivo_seguro.gravar(arquivo, dados)
    if r.get("erro"):
        return r["erro"]
    time.sleep(1.0)
    ficou = pagina.js(LER_ESTRELA % json.dumps(chave(boss)))
    return "" if ficou == str(n) else f"pedi {n}, a tela mostra {ficou}"


# ---------- preço no mercado (só consulta) ----------

PRECOS = CON / "precos_itens.json"


def sem_preco(loot, precos, agora, limite=10, validade=7 * 24 * 3600):
    """Nomes de itens do loot sem preço recente, os mais antigos primeiro."""
    nomes = {i["nome"].lower() for lista in loot.get("bosses", {}).values() for i in lista}
    velhos = [n for n in nomes if agora - precos.get(n, {}).get("quando", 0) > validade]
    return sorted(velhos, key=lambda n: (precos.get(n, {}).get("quando", 0), n))[:limite]


HISTORICO = CON.parent / "precos.csv"


def sem_preco_hoje(arquivo, hoje, limite=10):
    """Itens que o bot já acompanha e ainda não têm preço anotado hoje, os mais esquecidos primeiro."""
    try:
        linhas = [l.split(";") for l in Path(arquivo).read_text(encoding="utf-8").splitlines()]
    except OSError:
        return []
    ultimo = {l[1].strip().lower(): l[0][:10] for l in linhas if len(l) == 3 and l[1].strip().lower() != "huntera coin"}
    return sorted((n for n, d in ultimo.items() if d < hoje), key=lambda n: (ultimo[n], n))[:limite]


def cotar_loot(pagina, limite=10):
    """Olha a menor oferta no leilão de alguns itens do loot. Não compra nada. Na cidade."""
    from comprar import anotar_preco, cotar_item
    from retirar import fechar_janelas
    faltam = sem_preco(arquivo_seguro.ler(LOOT, {}), arquivo_seguro.ler(PRECOS, {}), time.time(), limite)
    faltam += [n for n in sem_preco_hoje(HISTORICO, time.strftime("%Y-%m-%d"), limite) if n not in faltam]
    try:
        for nome in faltam:
            preco = cotar_item(pagina, nome, 0)[1]
            if preco:
                anotar_preco(nome, preco)        # entra no histórico de 15 dias
            with arquivo_seguro.travado(PRECOS):
                dados = arquivo_seguro.ler(PRECOS, {})
                dados[nome] = {"preco": preco, "quando": int(time.time())}     # 0 = sem oferta agora
                arquivo_seguro.gravar(PRECOS, dados)
    finally:
        fechar_janelas(pagina)
    return len(faltam)


# ---------- desenho dos bosses (Bosstiary) ----------

def figuras_bosses(pagina, nomes):
    """Abre o Bosstiary uma vez e grava o desenho animado dos bosses que ainda não têm. Na cidade."""
    from retirar import fechar_janelas
    faltam = [n for n in nomes if not (ANIMADAS / f"{slug(n)}.gif").exists()]
    if not faltam:
        return 0
    fechar_janelas(pagina)
    pagina.js("document.querySelector('#nav-cyclopedia').click()")
    time.sleep(1.5)
    pagina.js("[...document.querySelectorAll('.cyclopedia-window button')].find(e => /^bosstiary$/i.test(e.innerText.trim()))?.click()")
    time.sleep(2)
    feitos = 0
    try:
        for n in faltam:
            seletor = '.cyclopedia-window [data-portrait=%s] canvas' % json.dumps(n)
            pagina.js("document.querySelector(%s)?.scrollIntoView({block: 'center'})" % json.dumps(seletor))
            time.sleep(0.5)
            feitos += figura_animada(pagina, n, seletor)
    finally:
        fechar_janelas(pagina)
    return feitos
