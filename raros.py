"""Drops raros (equipamento de boss ou de valor alto): marcam o destino do despacho como Depot e entram na lista drops.md."""
import base64
import datetime
import json
import re
import sys
import time
from pathlib import Path

import ajustes
from motor import inventario as _inv

AQUI = Path(__file__).parent
LISTA = AQUI / "drops.md"
MARCAS = AQUI / "raridade.json"      # o que o dono decidiu no painel: {nome: "raro" | "vender" | "bolsa" | "mercado"}
FAVORITOS = AQUI / "favoritos.json"   # itens que o dono quer acompanhar (lista de nomes)
JANELA_HORAS = ajustes.numero("janela_raros_horas", 24)                    # a contagem da janela zera sozinha: só vale o que caiu nas últimas 24 h
MOEDAS = {"gold coin", "platinum coin", "crystal coin"}
# Materiais de imbuement (dono, 22/12): sempre vão para o depot, sem aviso de item raro. Uma linha por imbuement.
MATERIAIS = {n.strip() for n in """
protective charm, sabretooth, vexclaw talon, rope belt, silencer claws, some grimeleech wings, vampire teeth, bloody pincers, piece of dead brain,
orc tooth, battle stone, moohtant horn, lion's mane, mooh'tah shell, war crystal, cyclops toe, ogre nose ring, warmaster's wristguards,
elven scouting glass, elven hoof, metal spike, elvish talisman, broken shamanic staff, strand of medusa hair, piece of scarab shell, brimstone shell,
frazzle skin, tarantula egg, mantassin tail, gold-brocaded cloth, fiery heart, green dragon scale, demon horn, frosty heart, seacrest hair,
polar bear paw, rorc feather, peacock feather fan, energy vein, swamp grass, poisonous slime, slime heart, pile of grave earth,
demonic skeletal hand, petrified scream, flask of embalming fluid, gloom wolf fur, mystical hourglass, piece of swampling wood, snake skin,
brimstone fangs, green dragon leather, blazing bone, draken sulphur, winter wolf fur, thick fur, deepling warts, wyvern talisman,
crawler head plating, wyrm scale, cultish robe, cultish mask, hellspawn tail, damselfly wing, compass, waspoid wing, fairy wings,
little bowl of myrrh, goosebump leather, wereboar hooves, crystallized anger, quill
""".split(",")}
VALOR_RARO = ajustes.numero("valor_raro", 500_000)          # valor no leilão a partir do qual um equipamento da caçada vai para o DP
EQUIPAMENTO = ("Armadura:", "Ataque:", "Defesa:", "Alcance:", "Vocação:", "Classificação:", "imbuement")

FECHAR_MENU = r"""(() => { document.querySelector('.context-backdrop')?.click();
  document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}));
  document.body.click(); })()"""
ABRIR_MENU = r"""((nome) => { document.querySelector('.context-backdrop')?.click();
  for (const s of document.querySelectorAll('.inventory-backpack .slot')) { const alvo = s.querySelector('canvas'); if (!alvo) continue;
  const r = s.getBoundingClientRect(), o = {bubbles: true, cancelable: true, button: 2, clientX: r.x + r.width / 2, clientY: r.y + r.height / 2};
  alvo.dispatchEvent(new MouseEvent('contextmenu', o)); const m = document.querySelector('.item-context-menu');
  if (m && m.innerText.split('\n')[0].trim().toLowerCase() === nome) return true; document.querySelector('.context-backdrop')?.click(); } return false; })(%s)"""
SUBMENU = r"""(() => { const b = [...document.querySelectorAll('.item-context-menu button, .item-context-menu > *')]
  .find(e => /^Destino do despacho/.test(e.innerText.trim())); if (!b) return false; b.click(); return true; })()"""
DEPOT = r"""(() => { const f = [...document.querySelectorAll('.context-flyout')].find(e => e.getBoundingClientRect().width); if (!f) return '';
  const b = [...f.querySelectorAll('button')]; const atual = b.find(e => e.innerText.trim().startsWith('•'))?.innerText.replace('•', '').trim();
  if (atual === ALVO) return 'já era ' + ALVO;
  const d = b.find(e => e.innerText.replace('•', '').trim() === ALVO); if (!d) return ''; d.click(); return ALVO + ' marcado'; })()"""


def lidos(pagina):
    """Itens da Mochila com o texto inteiro do item (sem o comparativo do equipado)."""
    saida = []
    for i in _inv.ler_slots(pagina, ".inventory-backpack .slot", nome_completo=True):
        texto = i["nome"].split("EQUIPADO")[0]
        nome = texto.split("\n")[0].strip().lower()
        valor = re.search(r"Valor no leil[ãa]o:\s*([\d.]+)", texto)
        saida.append({"nome": nome, "texto": texto, "qtd": i.get("qtd", 1),
                      "valor": int(valor.group(1).replace(".", "")) if valor else 0})
    return saida


def salvar_icones(pagina, nomes):
    """Guarda a figura de cada item citado (lida da Bolsa ou da Mochila) para a tela de loot."""
    from painel import icone_de
    faltam = {n for n in nomes if not icone_de(n).exists()}
    for area in ("satchel", "backpack"):
        if not faltam:
            break
        for i in _inv.ler_slots(pagina, f".inventory-{area} .slot", nome_completo=True, com_icone=True):
            nome = i["nome"].split("EQUIPADO")[0].split("\n")[0].strip().lower()
            if nome in faltam and i.get("icone"):
                caminho = icone_de(nome)
                caminho.parent.mkdir(parents=True, exist_ok=True)
                caminho.write_bytes(base64.b64decode(i["icone"].split(",", 1)[1]))
                faltam.discard(nome)
    return faltam


def e_equipamento(item):
    return any(t in item["texto"] for t in EQUIPAMENTO)


def so_serve_para_dp(item):
    """NPC não compra e o leilão não paga nada: a única saída é o depot."""
    npc = re.search(r"Valor no Npc:\s*(\S+)", item["texto"], re.I)
    return bool(npc) and not npc.group(1)[0].isdigit() and item["valor"] <= 1 and "training" not in item["nome"]


def destino_depot(pagina, nome, alvo="Depot"):
    if not pagina.js(ABRIR_MENU % json.dumps(nome)):
        return "menu não abriu"
    try:
        time.sleep(0.6)
        pagina.js(SUBMENU)
        time.sleep(0.8)
        r = pagina.js(DEPOT.replace("ALVO", json.dumps(alvo)))
        return r or f"opção {alvo} não apareceu"
    finally:
        pagina.js(FECHAR_MENU)
        time.sleep(0.3)


def marcas():
    try:
        return json.loads(MARCAS.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def config():
    return json.loads((AQUI / "config.json").read_text(encoding="utf-8"))


def na_bolsa():
    """Consumíveis que o dono mandou guardar na Bolsa (painel): nunca vão no despacho."""
    return {n for n, m in marcas().items() if m == "bolsa"}


def em_uso(nome, cfg):
    """Consumível ou peça que algum char usa: nunca é vendida, mesmo que marcada."""
    return (nome in na_bolsa() or any(nome == i["nome"] for lista in cfg.get("itens", {}).values() for i in lista)
            or any(nome in lista for c, lista in cfg.get("guardar", {}).items() if c != "_leia"))


def a_vender(cfg):
    """O que sai da Bolsa e vai no despacho: a lista do config mais o que o dono marcou como "não é raro"."""
    return set(cfg.get("vender", [])) | {n for n, m in marcas().items() if m == "vender" and not em_uso(n, cfg)}


def no_depot(cfg):
    """O que vai para o depot sem avisar: o que o dono marcou assim, mais os materiais de imbuement que ele não marcou de outro jeito."""
    decidido = marcas()
    fora = set(decidido) | set(cfg.get("vender", [])) | {n.lower() for n in favoritos()}
    return {n for n, m in decidido.items() if m == "depot"} | {n for n in MATERIAIS - fora if not em_uso(n, cfg)}


def marcar(nome, marca):
    """marca: "raro", "vender" (loja), "bolsa" (consumível), "mercado" (vai ao depot para vender no mercado), "depot" (guarda no depot sem avisar) ou "limpar"."""
    nome = nome.lower().strip()
    if marca == "vender" and (em_uso(nome, config()) or nome in MOEDAS):
        return False, f"{nome} é peça em uso ou consumível: não vou vender."
    atual = marcas()
    if marca == "limpar":
        atual.pop(nome, None)
    else:
        atual[nome] = marca
    MARCAS.write_text(json.dumps(atual, ensure_ascii=False, indent=1), encoding="utf-8")
    return True, f"{nome}: {marca}"


def horas_atras(quando, agora):
    """Horas desde um "dd/mm HH:MM" do drops.md (sem ano). None se não der para ler."""
    try:
        t = datetime.datetime.strptime(f"{agora.year} {quando}", "%Y %d/%m %H:%M")
    except ValueError:
        return None
    if t > agora + datetime.timedelta(days=1):         # virada de ano
        t = t.replace(year=agora.year - 1)
    return max((agora - t).total_seconds() / 3600, 0)


def favoritos():
    try:
        return json.loads(FAVORITOS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def favoritar(nome, ligado):
    nome = nome.lower().strip()
    atual = [n for n in favoritos() if n != nome] + ([nome] if ligado else [])
    FAVORITOS.write_text(json.dumps(atual, ensure_ascii=False, indent=1), encoding="utf-8")
    return True, f"{nome}: {'favorito' if ligado else 'tirado dos favoritos'}"


def lista():
    """Os itens do drops.md juntados por nome, para a janela do aplicativo. Moedas não entram."""
    from painel import icone_de, ler_drops
    cfg, decidido, itens, favs = config(), marcas(), {}, set(favoritos())
    agora = datetime.datetime.now()
    for d in ler_drops():
        nome = d["nome"]
        if nome in MOEDAS:
            continue
        horas = horas_atras(d["quando"], agora)
        if horas is None or horas > JANELA_HORAS:
            continue
        i = itens.setdefault(nome, {"nome": nome, "qtd": 0, "valor": "", "chars": [], "origens": []})
        i["qtd"] += int(d["qtd"]) if d["qtd"].isdigit() else 1
        if d["valor"] not in ("?", "1"):
            i["valor"] = d["valor"]
        for chave, v in (("chars", d["char"]), ("origens", d["origem"])):
            if v not in i[chave]:
                i[chave].append(v)
        i["quando"] = d["quando"]
        i["horas"] = round(horas, 1)
    for nome, i in itens.items():
        i["favorito"] = nome in favs
        figura = icone_de(nome)
        i["figura"] = base64.b64encode(figura.read_bytes()).decode() if figura.exists() else ""
        i["marca"] = decidido.get(nome) or ("vender" if nome in cfg.get("vender", []) else "depot" if nome in MATERIAIS else "")
        i["uso"] = em_uso(nome, cfg)
    return list(reversed(list(itens.values())))


def anotar(char, nome, qtd, valor, origem, destino):
    if not LISTA.exists():
        LISTA.write_text("# Drops para conferir\n\n| Quando | Char | Item | Qtd | Valor no leilão | Origem | Destino |\n|---|---|---|---|---|---|---|\n", encoding="utf-8")
    preco = f"{valor:,}".replace(",", ".") if valor else "?"
    with open(LISTA, "a", encoding="utf-8") as f:
        f.write(f"| {time.strftime('%d/%m %H:%M')} | {char} | {nome} | {qtd} | {preco} | {origem} | {destino} |\n")


def mochila(pagina):
    """{nome: quantidade} do que há na Mochila agora (None se não deu para ler)."""
    try:
        saida = {}
        for i in lidos(pagina):
            saida[i["nome"]] = saida.get(i["nome"], 0) + int(i.get("qtd") or 1)
        return saida
    except Exception:
        return None


def separar(pagina, char, proprios, de_boss=(), log=print):
    """Marca os raros da Mochila para o Depot. `proprios` são consumíveis e peças de uso (não mexer)."""
    cfg = config()
    calados = no_depot(cfg)
    vender, escolhidos = a_vender(cfg), {n for n, m in marcas().items() if m in ("raro", "mercado")} | calados
    candidatos = []
    for item in lidos(pagina):
        nome = item["nome"]
        do_boss = nome in de_boss
        automatico = e_equipamento(item) and (do_boss or item["valor"] >= VALOR_RARO)
        if not nome or nome in proprios or nome in vender or not (nome in escolhidos or automatico):
            continue
        candidatos.append(item)
    if not candidatos:
        return
    salvar_icones(pagina, {item["nome"] for item in candidatos})
    feitos = marcar_destinos_despacho(pagina, {item["nome"]: "Depot" for item in candidatos})
    for item in candidatos:
        nome = item["nome"]
        do_boss = nome in de_boss
        r = feitos.get(nome) or destino_depot(pagina, nome)
        if nome in calados:                  # material de imbuement e afins: guarda quieto, não entra na lista de raros
            if r != "já era Depot":
                log(f"{char}: {nome} vai para o depot: {r}")
            continue
        log(f"{char}: drop raro: {nome} ({item['valor']:,} gp) -> {r}".replace(",", "."))
        # Dono (21/12): drop de boss sempre entra na lista, mesmo se o item já estava marcado para o Depot
        # (antes só o primeiro de cada item aparecia e os seguintes sumiam da janela de itens raros).
        if r != "já era Depot" or do_boss:
            anotar(char, nome, item["qtd"], item["valor"], "boss" if do_boss else "caçada",
                   "DP no próximo despacho" if r in ("Depot marcado", "já era Depot") else f"conferir: {r}")


LER_DESTINO = r"""(() => { const f = [...document.querySelectorAll('.context-flyout')].find(e => e.getBoundingClientRect().width); if (!f) return '';
  return [...f.querySelectorAll('button')].find(e => e.innerText.trim().startsWith('\u2022'))?.innerText.replace('\u2022', '').trim() || ''; })()"""


LER_DESPACHO = r"""(async () => {
  const w = document.querySelector('.quick-sell-window');
  if (!w || !w.getBoundingClientRect().width) return null;
  const list = w.querySelector('.quick-sell-list');
  const mapa = new Map();
  const coletar = root => {
    for (const row of root.querySelectorAll('.quick-sell-row')) {
      const nome = (row.querySelector('.quick-sell-copy strong')?.innerText || '').trim().toLowerCase();
      if (!nome || mapa.has(nome)) continue;
      const preco = (row.querySelector('.quick-sell-copy small')?.innerText || '').trim();
      const total = (row.querySelector('.quick-sell-value')?.innerText || '').trim();
      const ativo = [...row.querySelectorAll('.quick-sell-routes button')]
        .find(b => b.classList.contains('active') || b.getAttribute('aria-pressed') === 'true');
      mapa.set(nome, {nome, destino: ativo ? ativo.innerText.trim() : '', preco, total});
    }
  };
  if (!list) {
    coletar(w);
    return [...mapa.values()];
  }
  list.scrollTop = 0;
  const passo = Math.max(120, list.clientHeight - 40);
  for (let i = 0; i < 40; i++) {
    await new Promise(r => setTimeout(r, 40));
    coletar(list);
    if (list.scrollTop + list.clientHeight >= list.scrollHeight - 2) break;
    const antes = list.scrollTop;
    list.scrollTop = Math.min(list.scrollHeight, list.scrollTop + passo);
    if (list.scrollTop === antes) break;
  }
  list.scrollTop = 0;
  return [...mapa.values()];
})()"""

MARCAR_DESPACHO = r"""(async (alvos) => {
  const w = document.querySelector('.quick-sell-window');
  if (!w || !w.getBoundingClientRect().width) return {};
  const saida = {};
  const nomes = Object.keys(alvos);
  if (!nomes.length) return saida;
  const list = w.querySelector('.quick-sell-list');
  const processar = root => {
    for (const row of root.querySelectorAll('.quick-sell-row')) {
      const nome = (row.querySelector('.quick-sell-copy strong')?.innerText || '').trim().toLowerCase();
      const quero = alvos[nome];
      if (!quero || nome in saida) continue;
      const btn = [...row.querySelectorAll('.quick-sell-routes button')]
        .find(b => b.innerText.trim().toLowerCase() === quero.toLowerCase());
      if (!btn || btn.disabled) { saida[nome] = 'indisponível'; continue; }
      const ativo = btn.classList.contains('active') || btn.getAttribute('aria-pressed') === 'true';
      if (!ativo) { btn.click(); saida[nome] = quero + ' marcado'; } else { saida[nome] = 'já era ' + quero; }
    }
  };
  if (!list) {
    processar(w);
    return saida;
  }
  list.scrollTop = 0;
  const passo = Math.max(120, list.clientHeight - 40);
  for (let i = 0; i < 40; i++) {
    await new Promise(r => setTimeout(r, 40));
    processar(list);
    if (nomes.every(n => n in saida)) break;
    if (list.scrollTop + list.clientHeight >= list.scrollHeight - 2) break;
    const antes = list.scrollTop;
    list.scrollTop = Math.min(list.scrollHeight, list.scrollTop + passo);
    if (list.scrollTop === antes) break;
  }
  list.scrollTop = 0;
  return saida;
})(%s)"""


def _abrir_despacho(pagina):
    if pagina.js("!!(document.querySelector('.quick-sell-window')?.getBoundingClientRect().width)"):
        return True, False
    clicou = pagina.js("""(() => {
      const c = document.querySelector('.hud-city-action.hud-quick-sell');
      if (c && c.getBoundingClientRect().width && !c.disabled) { c.click(); return true; }
      const h = document.querySelector('#nav-hunt-quick-sell');
      if (h && h.getBoundingClientRect().width && !h.disabled) { h.click(); return true; }
      return false;
    })()""")
    if not clicou:
        return False, False
    for _ in range(12):
        time.sleep(0.15)
        if pagina.js("!!(document.querySelector('.quick-sell-window')?.getBoundingClientRect().width)"):
            return True, True
    return False, False


def ler_destino(pagina, nome):
    """Só olha para onde o jogo manda o item no despacho; não muda nada."""
    if not pagina.js(ABRIR_MENU % json.dumps(nome)):
        return ""
    try:
        time.sleep(0.6)
        pagina.js(SUBMENU)
        time.sleep(0.8)
        return pagina.js(LER_DESTINO)
    finally:
        pagina.js(FECHAR_MENU)
        time.sleep(0.3)


def aprender_vendas(pagina, char, vistos, log=print):
    """O que o dono já mandou vender no despacho do jogo vira "vender" aqui, e sai da lista de itens raros."""
    cfg, conhecidas = config(), marcas()
    calados = no_depot(cfg)
    pendentes = [n for n in sorted({i["nome"] for i in lidos(pagina)})
                 if n and n not in vistos and n not in conhecidas and n not in MOEDAS and not em_uso(n, cfg) and n not in cfg.get("vender", []) and n not in calados]
    if not pendentes:
        return
    abriu, fechar_depois = _abrir_despacho(pagina)
    try:
        if abriu:
            itens_despacho = pagina.js(LER_DESPACHO) or []
            vistos.update(pendentes)
            mapa = {x["nome"]: x["destino"] for x in itens_despacho}
            for nome in pendentes:
                if mapa.get(nome) == "Vender":
                    marcar(nome, "vender")
                    log(f"{char}: {nome}: o jogo já manda vender, anotei como venda")
            return
    finally:
        if fechar_depois:
            pagina.js("document.querySelector('#quick-sell-close, .quick-sell-cancel')?.click()")
    for nome in pendentes:
        vistos.add(nome)
        if ler_destino(pagina, nome) == "Vender":
            marcar(nome, "vender")
            log(f"{char}: {nome}: o jogo já manda vender, anotei como venda")


def marcar_destinos_despacho(pagina, alvos):
    """Marca vários itens de uma vez na janela Despachar Loot (evita clique direito um a um). Devolve {nome: resultado}."""
    if not alvos:
        return {}
    abriu, fechar_depois = _abrir_despacho(pagina)
    if not abriu:
        return {}
    try:
        return pagina.js(MARCAR_DESPACHO % json.dumps(alvos)) or {}
    finally:
        if fechar_depois:
            pagina.js("document.querySelector('#quick-sell-close, .quick-sell-cancel')?.click()")


def main(args):
    if args[:1] == ["lista"]:
        print(json.dumps(lista(), ensure_ascii=False))
    elif args[:1] == ["favoritar"] and len(args) == 3 and args[2] in ("sim", "nao"):
        print(favoritar(args[1], args[2] == "sim")[1])
    elif args[:1] == ["marcar"] and len(args) == 3 and args[2] in ("raro", "vender", "bolsa", "mercado", "depot", "limpar"):
        deu, recado = marcar(args[1], args[2])
        print(recado)
        sys.exit(0 if deu else 1)


if __name__ == "__main__":
    main(sys.argv[1:])
