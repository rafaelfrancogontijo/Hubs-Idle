"""Bosses do dia, um a um (menos o Ragiaz): conjunto pelas fraquezas, sala privada, vigia de vida e drops.

Uso: python bosses.py                      (todos os disponíveis)
     python bosses.py "Plagueroot" ...     (só os citados)
     python bosses.py --plano              (só mostra o que montaria)
"""
from explorar import bless_completas
import json
import re
import sys
import time
import traceback
from pathlib import Path

import cofre
import figuras_jogo
import conjunto as k
import ajustes
import arquivo_seguro
import dano_medido
import manual
import hunt
import lutas
from motor import escolha_imbu
import raros
import registro
from anuncios import bloquear
from despachar import despachar
from fraquezas import BOSSES
from itens import bolsa, equipados, guardar
from retirar import fechar_janelas
import perfil
from motor import defesa as defesa_motor
from motor import inventario as inv_motor

AQUI = Path(__file__).parent
ESTADO = AQUI / "bosses_estado.json"
SALVOS = AQUI / "bosses_config.json"     # conjuntos já criados e Bosstiary já marcado (ficam guardados no jogo)
SUFIXO = {"Sudden Death Rune": "SD", "Icicle Rune": "gelo", "Fireball Rune": "fogo", "Stone Shower Rune": "terra",
          "Thunderstorm Rune": "energia", "Divine Missile": "missil", "Ethereal Spear": "lanca"}
CHARS = hunt.CHARS
MORTE_MINIMA = ajustes.numero("morte_minima", 75)        # abaixo disso o boss "resiste a morte": sem SD
OCUPADO = AQUI / "conhecimento" / "ocupado.flag"
MORTES_DO_DIA = AQUI / "conhecimento" / "bosses_mortes.json"     # {"dia": "dd/mm", "bosses": [onde morreram hoje]}
MAX_MORTES_NO_DIA = ajustes.numero("max_mortes_no_dia", 2)        # a segunda morte do dia encerra os bosses até amanhã
VIDA_DESISTIR = 35       # sai antes de morrer: uma morte custa milhões de XP e as 7 bless
VIDA_DESISTIR_PERIGOSO = 50  # em boss com histórico de hitkill/combo letal, sai mais cedo
GELO_MINIMO = 70                                          # receita que já venceu não vale se usa elemento abaixo disso
ESPADA_GELO = ajustes.numero("gelo_minimo", 90)           # abaixo disso o EK larga a winterblade (dono, 22/12: era 70)
EMPATE = ajustes.numero("empate_elementos", 5)               # até esta diferença (em pontos) os dois elementos valem juntos
PAR = {"MS": ("Energia", "Fogo"), "ED": ("Gelo", "Terra")}   # magos: um elemento do par, ou os dois se empatam

# (ação, dano médio lido no jogo, elemento). Magias em área contam: acertam o boss.
MAGIAS = {
    "MS": [("Rage of the Skies", 1338, "Energia"), ("Energy Wave", 888, "Energia"), ("Great Energy Beam", 738, "Energia"),
           ("Ultimate Energy Strike", 831, "Energia"), ("Strong Energy Strike", 532, "Energia"), ("Energy Beam", 381, "Energia"),
           ("Hell's Core", 1518, "Fogo"), ("Ultimate Flame Strike", 831, "Fogo"), ("Great Fire Wave", 532, "Fogo"),
           ("Strong Flame Strike", 532, "Fogo")],
    "ED": [("Terra Burst", 1171, "Terra"), ("Wrath of Nature", 1015, "Terra"), ("Ultimate Terra Strike", 860, "Terra"),
           ("TPersonagem MS", 733, "Terra"), ("Strong Terra Strike", 549, "Terra"), ("Eternal Winter", 1202, "Gelo"),
           ("Ice Burst", 1171, "Gelo"), ("Strong Ice Wave", 868, "Gelo"), ("Ultimate Ice Strike", 860, "Gelo"),
           ("Strong Ice Strike", 549, "Gelo")],
    "RP": [("Strong Ethereal Spear", 803, "Físico"), ("Divine Grenade", 256, "Sagrado"), ("Divine Caldera", 256, "Sagrado")],
}
# Preenchimento: a ação sempre pronta (2s), por último na barra.
FILLER = {
    "MS": [("Sudden Death Rune", 834, "Morte"), ("Fireball Rune", 380, "Fogo"), ("Icicle Rune", 380, "Gelo"),
           ("Thunderstorm Rune", 305, "Energia")],
    "ED": [("Sudden Death Rune", 864, "Morte"), ("Icicle Rune", 392, "Gelo"), ("Fireball Rune", 392, "Fogo"),
           ("Stone Shower Rune", 313, "Terra")],
    "RP": [("Sudden Death Rune", 328, "Morte"), ("Divine Missile", 180, "Sagrado"), ("Ethereal Spear", 183, "Físico")],
}
ATAQUES = {n for tabela in (MAGIAS, FILLER) for l in tabela.values() for n, _, _ in l} | {
    "Terra Strike", "Ice Strike", "Energy Strike", "Flame Strike", "Avalanche Rune", "Great Fireball Rune", "Stone Shower Rune",
    "Thunderstorm Rune"}
ESPADAS = {"winterblade": ("Gelo", 40), "gnome sword": ("Energia", 42), "summerblade": ("Fogo", 41)}
# O dono escolhe no Hub com que arma o knight joga: é a skill que treina, e o bot não troca para outro tipo.
TREINO_EK = {"sword": "Sword Fighting", "axe": "Axe Fighting", "club": "Club Fighting"}


def tipo_arma_ek(bot="principal", padrao="sword"):
    """Cada knight tem a sua: "principal" (os quatro) e "farm"."""
    tipo = arquivo_seguro.ler(AQUI / "conhecimento" / "arma_ek.json", {}).get(bot)
    return tipo if tipo in TREINO_EK else padrao


ARMA_PADRAO = {"EK": "winterblade", "ED": "jungle rod", "MS": "dream blossom staff"}   # jungle rod: gelo, com crítico

LIMPAR = ("(() => { for (let i = 0; i < 5; i++) { const b = [...document.querySelectorAll('.action-condition-list button')]"
          ".find(b => b.innerText.trim() === '×'); if (!b) break; b.click(); } })()")
BOTAO = r"""((re) => { const b = [...document.querySelectorAll('button')].find(e => e.getBoundingClientRect().width && !e.disabled
  && new RegExp(re, 'i').test(e.innerText.trim())); if (!b) return ''; const t = b.innerText.replace(/\s+/g, ' ').trim(); b.click(); return t; })(%s)"""
ABRIR_BOSS = r"""((nome) => { const b = [...document.querySelectorAll('[class*=window] button')].find(
  e => e.getBoundingClientRect().width && e.innerText.split('\n').some(l => l.replace('BOOSTADO', '').trim() === nome));
  if (!b) return false; b.click(); return true; })(%s)"""
TELA = r"""(() => { const w = [...document.querySelectorAll('.hunt-window, [class*=window]')].find(e => e.getBoundingClientRect().width
  && /Aventuras/.test(e.innerText)); return w ? w.innerText.replace(/\s+/g, ' ') : ''; })()"""
BOSSTIARY = r"""((nome, caminho, luta) => { const w = document.querySelector('.cyclopedia-window');
  const row = [...w.querySelectorAll('.cyc-boss-row, .cyc-boss-podium-card')].find(r => r.querySelector('h4')?.innerText.trim() === nome);
  if (!row) return 'sem linha';
  const feito = [];
  for (const l of row.querySelectorAll('label')) { const s = l.querySelector('select'), rot = l.querySelector('span')?.innerText.trim().toLowerCase();
    const alvo = rot === 'run' ? caminho : rot === 'boss' ? luta : null; if (!s || !alvo) continue;
    const o = [...s.options].find(o => o.text.trim() === alvo); if (!o) return 'sem o conjunto ' + alvo;
    s.value = o.value; s.dispatchEvent(new Event('change', {bubbles: true})); feito.push(rot); }
  return feito.length === 2 ? 'ok' : 'campos: ' + feito.join(','); })(%s, %s, %s)"""
VIDA = r"""(() => { const b = [...document.querySelectorAll('.hud-bar')].map(e => ((e.querySelector('span') || e).textContent.match(/([\d.]+)\s*\/\s*([\d.]+)/) || []).slice(1)
    .map(v => +v.replace(/\D/g, ''))).filter(a => a.length);
  const pct = a => a ? Math.round(100 * a[0] / a[1]) : null;
  const vis = e => !!(e && e.getBoundingClientRect().width);
  return {hp: pct(b[0]), mana: pct(b[1]), luta: vis(document.querySelector('.boss-hud'))
      || [...document.querySelectorAll('button')].some(e => /DESISTIR DO BOSS/i.test(e.innerText) && vis(e)),
    chefe: vis(document.querySelector('.boss-hud')),
    fim: [...document.querySelectorAll('button')].some(e => e.innerText.trim() === 'Continuar' && vis(e)),
    morto: vis(document.querySelector('.death-overlay'))}; })()"""
RECOMPENSA = r"""(() => { const m = document.body.innerText.match(/SUA RECOMPENSA([\s\S]*?)★/i);
  const t = /Boss Derrotado/i.test(document.body.innerText) ? 'derrotado' : /morreu|caiu|derrota|tempo/i.test(
    document.body.innerText.match(/SUA RECOMPENSA[\s\S]{0,200}/i)?.[0] || '') ? 'perdido' : '';
  return {fim: t, texto: m ? m[1].trim() : ''}; })()"""
EQUIPAR = r"""(async (nome) => { // setTimeout é freado em aba escondida: espera por MessageChannel
  const pausa = () => new Promise(r => { const fim = performance.now() + 120, c = new MessageChannel(); c.port1.onmessage = () => performance.now() < fim ? c.port2.postMessage(0) : r(); c.port2.postMessage(0); });
  for (const s of document.querySelectorAll('.inventory-satchel .slot')) { const alvo = s.querySelector('canvas'); if (!alvo) continue;
    const r = s.getBoundingClientRect();
    alvo.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, cancelable: true, button: 2, clientX: r.x + r.width / 2, clientY: r.y + r.height / 2})); await pausa();
    const m = document.querySelector('.context-menu');
    if (m && m.innerText.split('\n')[0].trim().toLowerCase() === nome) {
      const b = [...m.querySelectorAll('button')].find(b => b.innerText.trim() === 'Equipar'); if (!b) return 'sem Equipar'; b.click(); return 'ok'; }
    document.body.click(); await pausa(); }
  return 'não achei'; })(%s)"""


def escolha_do_dono():
    """Janela "Bosses" do Hub: {"pular": [...], "novos": [...], "sem_fraqueza": [...]}."""
    try:
        return json.loads((AQUI / "conhecimento" / "bosses_escolha.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def conhecidas(boss):
    """Tem monstros anotados, ou o dono mandou entrar mesmo sem (plano neutro, os dois elementos)."""
    cfg = json.loads((AQUI / "config.json").read_text(encoding="utf-8"))
    if em_teste(boss) or boss in cfg.get("bosses_sem_fraqueza", []) or boss in escolha_do_dono().get("sem_fraqueza", []):
        return True
    dados = json.loads((AQUI / "bosses.json").read_text(encoding="utf-8"))
    return bool(dados.get("medidos", {}).get(boss)) or any(m in dados["monstros"] for m in dados["bosses"].get(boss, []))


def receita(boss, c):
    """Conjuntos que já venceram o boss, menos se usam um elemento que os monstros do caminho resistem."""
    guardado = cofre.ler()["boss"].get(boss, {}).get(c)
    if not guardado or sem_area(boss) or (c == "EK" and set(guardado) == {"Bosses"}):    # 'Bosses' fixo não é receita
        return None
    res, nomes = resistencias(boss), " ".join(guardado).lower()
    ruim = any(e.lower() in nomes and res[e] < GELO_MINIMO for e in ("Fogo", "Energia", "Gelo", "Terra"))
    if not ruim and c in PAR:
        hoje = {e for n, _, e in MAGIAS[c] if n in barras_de(res).get(c, [])}
        ruim = bool(elementos_do_conjunto(c, guardado[1]) - hoje)
    if not ruim and c in PAR:
        # Mago que ignora um elemento claramente melhor (mais de EMPATE pontos acima do melhor usado): receita ruim
        usados = [e for e in PAR[c] if e.lower() in nomes]
        if usados and max(res[e] for e in PAR[c]) - max(res[e] for e in usados) > EMPATE:
            ruim = True
    return None if ruim else guardado


def elementos_do_conjunto(c, nome):
    """Elementos das magias de um conjunto de mago, pelo nome: 'B energia+fogo SD' → Energia e Fogo."""
    partes = (nome or "").split()
    magias = partes[1].lower() if len(partes) > 1 else ""        # o 3º pedaço é a runa
    return {e for e in PAR.get(c, ()) if e.lower() in magias}


def arma_do_mago(c, res, usados):
    """A wand/rod é do elemento que as magias batem (dono, 22/12: arma e magias têm de combinar)."""
    primeiro, segundo = PAR[c]                                   # MS: Energia, Fogo · ED: Gelo, Terra
    usados = [e for e in PAR[c] if e in usados] or list(PAR[c])
    if len(usados) == 1:
        elemento = usados[0]
    elif c == "MS":                                              # empate: a limb (fogo) tem crítico
        elemento = segundo if res[segundo] >= res[primeiro] - EMPATE else primeiro
    else:                                                        # empate: a jungle rod (gelo) tem crítico
        elemento = segundo if res[segundo] - res[primeiro] > EMPATE else primeiro
    if c == "MS":
        return "energized limb" if elemento == "Fogo" else ARMA_PADRAO["MS"]
    return "muck rod" if elemento == "Terra" else ARMA_PADRAO["ED"]


def registrar_fraqueza_medida(alvo, medidos):
    """Grava no bosses.json['medidos'] as resistências medidas em combate/teste."""
    arq = AQUI / "bosses.json"
    with arquivo_seguro.travado(arq):
        dados = json.loads(arq.read_text(encoding="utf-8"))
        dados.setdefault("medidos", {})[alvo] = {k: round(v, 1) for k, v in medidos.items()}
        arquivo_seguro.gravar(arq, dados)
    return dados["medidos"][alvo]


def resistencias(boss):
    """Média dos monstros do caminho. Sem monstros, tudo neutro (o boss não mostra resistência)."""
    dados = json.loads((AQUI / "bosses.json").read_text(encoding="utf-8"))
    nomes_bichos = [m for m in dados["bosses"].get(boss, []) if m in dados["monstros"]]
    reais = [m for m in nomes_bichos if not m.startswith("mapa de ")]        # o provisório só vale sem monstro real
    bichos = [dados["monstros"][m] for m in (reais or nomes_bichos)]
    nomes = ("Físico", "Fogo", "Terra", "Energia", "Gelo", "Sagrado", "Morte")
    media = {e: (sum(b.get(e, 100) for b in bichos) / len(bichos) if bichos else 100) for e in nomes}
    return {**media, **dados.get("medidos", {}).get(boss, {})}      # o que foi medido no próprio boss vale mais


BURSTS = {"Rage of the Skies", "Hell's Core", "Eternal Winter", "Wrath of Nature", "Ice Burst", "Terra Burst"}


def barras_de(res):
    """Rotação de cada um para essas resistências."""
    efetivo = lambda a: dano_medido.dano(c, a[0], a[1]) * res[a[2]] / 100     # medido nas lutas vale mais
    barras = {}
    for c in ("MS", "ED", "RP"):
        filler = max((a for a in FILLER[c] if a[2] != "Morte" or res["Morte"] >= MORTE_MINIMA or c == "RP"), key=efetivo)
        dano_filler = efetivo(filler)
        par = PAR.get(c)
        vale = lambda a: (not par or res[a[2]] >= max(res[e] for e in par) - EMPATE or (a[0] in BURSTS and res[a[2]] >= GELO_MINIMO))
        fortes = sorted(
            (a for a in MAGIAS[c] if res[a[2]] > 0 and efetivo(a) > dano_filler and (vale(a) or (c == "RP" and res[a[2]] >= 80))),
            key=efetivo, reverse=True)
        nomes = [a[0] for a in fortes]
        if "Ice Burst" in nomes and "Terra Burst" in nomes:     # dividem o cooldown
            nomes.remove("Ice Burst" if nomes.index("Ice Burst") > nomes.index("Terra Burst") else "Terra Burst")
        barras[c] = nomes + [filler[0]]                          # rotação completa; a runa fecha os buracos
    return barras


# Teste de elementos: os quatro juntos cobrem os sete. Uma runa só por personagem (a primeira sempre toma a vez).
ARSENAL = {"MS": ["Rage of the Skies", "Hell's Core", "Great Fire Wave", "Energy Wave", "Sudden Death Rune"],
           "ED": ["Terra Burst", "Eternal Winter", "TPersonagem MS", "Strong Ice Wave", "Sudden Death Rune"],
           "RP": ["Strong Ethereal Spear", "Divine Caldera", "Divine Grenade", "Sudden Death Rune"]}
TESTE = AQUI / "conhecimento" / "teste_elementos.json"


# Bosses em que magia de área é proibida: matar os bichos em volta cura o boss (dono, 22/12: os dragões do Ragiaz).
SEM_AREA = ("Ragiaz",)
UM_ALVO = {"MS": ("Ultimate Energy Strike", "Strong Energy Strike", "Ultimate Flame Strike", "Strong Flame Strike"),
           "ED": ("Ultimate Terra Strike", "Strong Terra Strike", "Ultimate Ice Strike", "Strong Ice Strike"),
           "RP": ("Strong Ethereal Spear",)}
EK_UM_ALVO = ["Annihilation", "Brutal Strike", "Whirlwind Throw"]
ATAQUES |= set(EK_UM_ALVO) | {"Fierce Berserk", "Front Sweep", "Berserk", "Groundshaker", "Executioner's Throw"}


# Knight nos bosses (dono, 22/12): no boss o golpe forte de um alvo vem primeiro (a área também acerta o boss e
# preenche); no caminho a área vem primeiro. Os mesmos seis ataques nos dois, só muda a prioridade.
EK_FOCO = ["Annihilation", "Fierce Berserk", "Front Sweep", "Executioner's Throw", "Brutal Strike", "Whirlwind Throw"]
EK_MULTI = ["Fierce Berserk", "Front Sweep", "Executioner's Throw", "Annihilation", "Brutal Strike", "Whirlwind Throw"]


# números de partida do knight, até haver dano medido
EK_PARTIDA = {"Annihilation": 2000, "Fierce Berserk": 1400, "Front Sweep": 1300, "Executioner's Throw": 1200,
              "Brutal Strike": 520, "Whirlwind Throw": 310}
EK_EM_AREA = ("Fierce Berserk", "Front Sweep", "Executioner's Throw")


def ek_foco():
    return sorted(EK_FOCO, key=lambda n: -dano_medido.dano("EK", n, EK_PARTIDA[n]))


def ek_multi():
    return sorted(ek_foco(), key=lambda n: n not in EK_EM_AREA)     # no caminho a área primeiro


def sem_area(boss):
    if not boss:
        return False
    cfg = arquivo_seguro.ler(AQUI / "config.json", {})
    return boss in SEM_AREA or boss in cfg.get("bosses_sem_area", [])


# Elementos quase sem efeito (luta de 22/12: a cápsula levou 10% de terra, os Death Dragons 0% de morte; guias do Tibia).
FRACOS_DEMAIS = {"Ragiaz": ("Terra", "Morte")}


def barras_um_alvo(res):
    """Só magias e runas que acertam um alvo, da mais forte para a mais fraca; a runa fecha a barra."""
    efetivo = lambda a: dano_medido.dano(c, a[0], a[1]) * res[a[2]] / 100     # medido nas lutas vale mais
    barras = {"EK": list(EK_UM_ALVO)}
    for c, nomes in UM_ALVO.items():
        fortes = sorted((a for a in MAGIAS[c] if a[0] in nomes and res[a[2]] > 0), key=efetivo, reverse=True)
        runas = [a for a in FILLER[c] if a[0] in ("Sudden Death Rune", "Icicle Rune", "Fireball Rune",
                                                  "Divine Missile") and res[a[2]] > 0]
        barras[c] = [a[0] for a in fortes] + [max(runas, key=efetivo)[0]]
    return barras


def em_teste(boss):
    return bool(boss) and boss in escolha_do_dono().get("testar", [])


def plano(boss, res=None):
    res = res or resistencias(boss)               # o perfil de caçada passa as resistências dos monstros do local
    if sem_area(boss):                                              # vale mais que o teste de elementos
        res = {**res, **dict.fromkeys(FRACOS_DEMAIS.get(boss, ()), 0)}
        barras = barras_um_alvo(res)
    else:
        barras = {c: list(v) for c, v in ARSENAL.items()} if em_teste(boss) else barras_de(res)
    # A winterblade é a única com crítico (Strike) imbuído: só troca se os monstros resistem a gelo.
    espada = "winterblade" if res["Gelo"] >= ESPADA_GELO else max(ESPADAS, key=lambda s: ESPADAS[s][1] * res[ESPADAS[s][0]] / 100)
    # elementos do par que o mago bate; se a resistência tirou todos, vale o menos resistido
    usa = lambda c: {e for n, _, e in MAGIAS[c] if n in barras[c] and e in PAR.get(c, (e,))} or (
        {max(PAR[c], key=lambda e: res[e])} if c in PAR else set())
    if boss and not sem_area(boss):
        barras["EK"] = ek_foco()
    energia, fogo = "Energia" in usa("MS"), "Fogo" in usa("MS")
    gelo, terra = "Gelo" in usa("ED"), "Terra" in usa("ED")
    caminho = {"EK": "B EK area" if boss else "Bosses",
               "MS": "MS fogo+energia" if energia and fogo else "MS fogo" if fogo else "MS energia",
               "ED": "ED gelo+terra" if gelo and terra else "ED gelo" if gelo else "ED terra",
               "RP": "RP hunt"}

    armas = {"EK": espada if tipo_arma_ek() == "sword" else ""}       # machado ou clava: fica a que ele usa
    for c in ("MS", "ED"):
        # no boss com conjunto que já venceu, a arma segue as magias desse conjunto
        venceu = receita(boss, c) if boss else None
        armas[c] = arma_do_mago(c, res, elementos_do_conjunto(c, venceu[1]) if venceu else usa(c))
    if em_teste(boss) and not sem_area(boss):
        caminho = {**dict.fromkeys(caminho, "Bosses"), "EK": caminho["EK"]}   # o arsenal vale no caminho também
    return {"barras": barras, "caminho": caminho, "armas": armas}


def equipar(b, c, arma):
    """Veste o item da Bolsa. Devolve o que saiu do lugar (para poder vestir de volta)."""
    arma = (arma or "").strip().lower()
    if not arma or (c == "EK" and arma in ESPADAS and tipo_arma_ek() != "sword"):     # perfil antigo pede espada
        return set()
    p = b.abas[c]
    if inv_motor.esta_equipado(p, arma):
        return set()
    antes = inv_motor.nomes_equipados_validos(equipados(p))
    r = p.js(EQUIPAR % json.dumps(arma))
    b.log(f"{c}: equipar {arma}: {r}")
    padrao = ARMA_PADRAO.get(c)
    if "não achei" in str(r) and padrao and padrao != arma:      # o char não tem a arma ideal: usa a de sempre
        r = "já vestida" if inv_motor.esta_equipado(p, padrao) else p.js(EQUIPAR % json.dumps(padrao))
        b.log(f"AVISO: {c}: não tem {arma}; uso {padrao} ({r}). As magias seguem o banco de resistências")
    time.sleep(1.5)
    # a arma que saiu vai para a Mochila, e de lá o despacho a venderia
    saiu = {n for n in (antes - inv_motor.nomes_equipados_validos(equipados(p))) if n}
    if saiu:
        for movido in guardar(p, saiu):
            b.log(f"{c}: Mochila -> Bolsa: {movido}")
    return saiu


PROTECAO = ("might ring",)       # vestido nos bosses que já mataram ou quase mataram alguém
COLAR_ELEMENTAL = {
    "Gelo": ("glacier amulet", "collar of blue plasma"),
    "Fogo": ("magma amulet", "collar of red plasma"),
    "Terra": ("terra amulet", "collar of green plasma"),
    "Energia": ("lightning pendant", "collar of blue plasma"),
    "Morte": ("necklace of the deep", "koshei's ancient amulet"),
    "Físico": ("stone skin amulet", "collar of red plasma"),
}


def _diario_perigoso(boss):
    try:
        linhas = registro.DIARIO.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return False
    for linha in linhas:
        try:
            r = json.loads(linha)
        except ValueError:
            continue
        if r.get("tipo") == "boss" and r.get("boss") == boss and (
                r.get("resultado") == "morte" or min((r.get("vida_minima") or {"x": 100}).values()) < 45):
            return True
    return False


def cfg_de_risco(cfg):
    """A lista de perigosos do config mais os que o dono marcou na janela Bosses (dono, 22/12)."""
    escolha = escolha_do_dono() or {}
    return {**cfg, "bosses_dano_alto": sorted(set(cfg.get("bosses_dano_alto", [])) | set(escolha.get("perigosos", []))),
            "bosses_dono_tranquilo": escolha.get("tranquilos", [])}


def boss_perigoso(b, boss):
    """Classificação preventiva: config, lista padrão de alto risco, análise de morte ou diário."""
    import morte
    hist = {boss: morte.protecao_recomendada(boss)}
    pl = defesa_motor.plano_boss(boss, cfg_de_risco(b.cfg), hist, diario_perigoso=_diario_perigoso(boss))
    return bool(pl.aneis or pl.colares)


def limite_fuga(boss):
    import morte
    hist = {boss: morte.protecao_recomendada(boss)}
    return defesa_motor.plano_boss(boss, cfg_de_risco(arquivo_seguro.ler(AQUI / "config.json", {})), hist).limite_fuga_hp


def proteger(b, boss):
    """Might ring e colar elemental/SSA preventivos antes do boss perigoso; restaura depois."""
    restaurar_protecao(b)
    import morte
    rec = morte.protecao_recomendada(boss)
    pl_def = defesa_motor.plano_boss(boss, cfg_de_risco(b.cfg), {boss: rec}, diario_perigoso=_diario_perigoso(boss))
    if not (pl_def.aneis or pl_def.colares):
        return
    extras = []
    if rec.get("combo_letal"):
        extras.append(f"combo {rec['combo_letal']}")
    elif rec.get("maior_golpe"):
        extras.append(f"golpe {rec['maior_golpe']}")
    if pl_def.motivo:
        extras.append(pl_def.motivo)
    detalhe = f" ({', '.join(extras)})" if extras else ""
    b.log(f"{boss}: proteção preventiva nos quatro{detalhe}")
    for c in CHARS:
        na_bolsa = {str(i.get("nome") or "").strip().lower() for i in bolsa(b.abas[c]) if i.get("nome")}
        itens_vestir = list(pl_def.aneis)
        colar = next((n for n in pl_def.colares if n in na_bolsa), None)
        if colar:
            itens_vestir.append(colar)
        for item in itens_vestir:
            if item not in na_bolsa:
                b.log(f"AVISO: {c}: sem {item} na Bolsa")
                continue
            saiu = b.tentar(f"{item} no {c}", equipar, b, c, item)
            if saiu:
                b.protecao_antes.setdefault(c, set()).update(n for n in saiu if n and n.strip())


def restaurar_protecao(b):
    for c, nomes in list(getattr(b, "protecao_antes", {}).items()):
        for nome in nomes:
            if nome and str(nome).strip():
                b.tentar(f"vestir {nome} de volta no {c}", equipar, b, c, nome)
    b.protecao_antes = {}


def nome_do_conjunto(c, barra):
    """Ex.: 'B energia SD'. Bosses com os mesmos elementos usam o mesmo conjunto salvo."""
    if c == "EK":
        return "B fisico 1alvo" if barra == EK_UM_ALVO else "B EK foco" if barra == ek_foco() else "B EK area"
    elementos = sorted({e.lower().replace("á", "a").replace("í", "i") for n, _, e in MAGIAS[c] if n in barra[:-1]})
    so_um = all(n in UM_ALVO[c] for n in barra[:-1])
    return " ".join(["B", "+".join(elementos), SUFIXO[barra[-1]]] + (["1alvo"] if so_um else []))


def salvos():
    return arquivo_seguro.ler(SALVOS, {"conjuntos": {}, "bosstiary": {}})


def gravar_salvos(dados):
    arquivo_seguro.gravar(SALVOS, dados)


def mudar_salvos(mudanca):
    """Relê, aplica mudanca(dados) e grava, tudo sob a trava (os chars rodam em paralelo)."""
    with arquivo_seguro.travado(SALVOS):
        dados = salvos()
        mudanca(dados)
        gravar_salvos(dados)


def garantir_conjunto(b, c, barra):
    """Devolve o nome do conjunto salvo com essa barra, criando na primeira vez."""
    p, nome, dados = b.abas[c], nome_do_conjunto(c, barra), salvos()
    existe = nome in k.opcoes(p)
    if existe and dados["conjuntos"].get(c, {}).get(nome) == barra:
        return nome
    if not existe and not (k.usar(p, "Bosses") and k.salvar_como(p, nome)):
        b.log(f"AVISO: {c}: não criei o conjunto {nome}, uso o Bosses")
        montar(b, c, "Bosses", barra)
        return "Bosses"
    if montar(b, c, nome, barra):
        mudar_salvos(lambda d: d["conjuntos"].setdefault(c, {}).__setitem__(nome, barra))
        b.log(f"{c}: conjunto '{nome}' conferido: {', '.join(barra)}")
    if k.usar(p, nome):
        cofre.anotar_codigo(p, c, nome)
    return nome


def montar(b, c, conjunto, desejado):
    """Deixa as ações de ataque do conjunto iguais à lista, na ordem de prioridade."""
    p = b.abas[c]
    k.fechar(p)
    k.abrir(p, conjunto)
    grade = [n.replace(" (desligada)", "") for n in k.grade(p)]
    ataques = [i for i, n in enumerate(grade) if n in ATAQUES]
    if [grade[i] for i in ataques] != desejado or any("(desligada)" in k.grade(p)[i] for i in ataques):
        vagos = [i for i, n in enumerate(grade) if n == "Definir ação"]
        casas = sorted(ataques + vagos[:max(0, len(desejado) - len(ataques))])
        for n, acao in zip(casas, desejado):
            k.abrir_slot(p, n)
            if not k.escolher(p, "Runas" if "Rune" in acao else "Magias", acao):
                b.log(f"AVISO: {c}: não achei a ação {acao}")
            k.ligar(p, True)
            p.js(LIMPAR)
            time.sleep(0.3)
            k.confirmar_slot(p)
        for n in casas[len(desejado):]:
            k.abrir_slot(p, n)
            p.js("[...document.querySelectorAll('.action-editor-buttons button')].find(b => b.innerText.trim() === 'Remover da barra')?.click()")
            time.sleep(0.8)
            p.js("document.querySelector('.action-close')?.click()")
            time.sleep(0.4)
        if not k.gravar(p, conjunto):
            b.log(f"AVISO: {c}: não salvei o conjunto {conjunto}")
    k.fechar(p)
    k.abrir(p, conjunto)
    ficou = [n.replace(" (desligada)", "") for n in k.grade(p) if n.replace(" (desligada)", "") in ATAQUES]
    k.fechar(p)
    certo = ficou == desejado
    if not certo:
        b.log(f"AVISO: {c}: {conjunto} ficou {ficou}, devia ser {desejado}")
    k.usar(p, "Default")
    k.usar(p, conjunto)
    bloqueados = p.js("[...document.querySelectorAll('.slot-missing')].filter(e => e.getBoundingClientRect().width).map(e => e.title)")
    if bloqueados:
        b.log(f"AVISO: {c}: {conjunto}: ação bloqueada: {bloqueados[0]}")
    return certo


def bosstiary(b, c, boss, caminho, luta):
    p = b.abas[c]
    fechar_janelas(p)
    p.js("document.querySelector('#nav-cyclopedia').click()")
    time.sleep(1.5)
    p.js("[...document.querySelectorAll('.cyclopedia-window button')].find(e => e.innerText.trim() === 'BOSSTIARY')?.click()")
    time.sleep(1.5)
    r = p.js(BOSSTIARY % (json.dumps(boss), json.dumps(caminho), json.dumps(luta)))
    if r == "ok":
        mudar_salvos(lambda d: d["bosstiary"].setdefault(c, {}).__setitem__(boss, [caminho, luta]))
    else:
        b.log(f"AVISO: {c}: Bosstiary de {boss}: {r}")
    time.sleep(0.5)
    p.js("[...document.querySelectorAll('.cyclopedia-window button')].find(e => e.getAttribute('aria-label') === 'Fechar' || e.innerText.trim() === '×')?.click()")


# Chave: False = o bot NÃO liga estrela sozinho (o dono escolhe à mão, em Padrão, no Bosstiary).
BONUS_AUTOMATICO = False

# Bônus de drop: ★1 (o mais barato; cobra 5 pontos e gold a cada run) onde o jogo já liberou estrela.
BONUS = r"""(() => { const feitos = []; for (const s of document.querySelectorAll('.cyclopedia-window select[data-pattern-boss]')) {
  if (s.disabled || s.value !== '0') continue; const o = [...s.options].find(o => o.value === '1' && !o.disabled); if (!o) continue;
  s.value = '1'; s.dispatchEvent(new Event('change', {bubbles: true})); feitos.push(s.dataset.patternBoss); } return feitos; })()"""


def ativar_bonus(b):
    for c in CHARS:
        p = b.abas[c]
        fechar_janelas(p)
        p.js("document.querySelector('#nav-cyclopedia').click()")
        time.sleep(1.5)
        p.js("[...document.querySelectorAll('.cyclopedia-window button')].find(e => /^bosstiary$/i.test(e.innerText.trim()))?.click()")
        time.sleep(1.5)
        novos = p.js(BONUS)
        if novos:
            b.log(f"{c}: bônus ★ ligado em: {', '.join(novos)}")
        time.sleep(0.5)
        fechar_janelas(p)


RUNAS = {"Gelo": "Avalanche Rune", "Fogo": "Great Fireball Rune", "Energia": "Thunderstorm Rune", "Terra": "Stone Shower Rune"}


def conjunto_de_caminho(b, c, boss, base):
    """Os conjuntos de caça trazem a runa da caçada: no caminho do boss vale a fraqueza dos monstros dele."""
    res = resistencias(boss)
    elemento = max(RUNAS, key=lambda e: res[e])
    if c == "EK" or res[elemento] - min(res[e] for e in RUNAS) <= EMPATE:
        return base
    runa, p = RUNAS[elemento], b.abas[c]
    nome = f"R {base.split()[-1]} {elemento.lower()}"[:24]
    if nome in k.opcoes(p):
        return nome
    k.fechar(p)
    k.abrir(p, base)
    casas = [i for i, n in enumerate(k.grade(p)) if n.replace(" (desligada)", "") in RUNAS.values()]
    atual = k.grade(p)[casas[0]] if casas else None
    k.fechar(p)
    if not casas or atual == runa:
        return base
    if not (k.usar(p, base) and k.salvar_como(p, nome)):
        b.log(f"AVISO: {c}: não criei o conjunto de caminho {nome}")
        return base
    k.fechar(p)
    k.abrir(p, nome)
    k.abrir_slot(p, casas[0])
    ok = k.escolher(p, "Runas", runa)
    k.ligar(p, True)
    k.confirmar_slot(p)
    ok = k.gravar(p, nome) and ok
    k.fechar(p)
    b.log(f"{c}: conjunto de caminho '{nome}' criado com {runa}" if ok else f"AVISO: {c}: confira o conjunto {nome}")
    return nome


def rota(b, c, boss, base):
    nome = conjunto_de_caminho(b, c, boss, base)
    mudar_salvos(lambda d: d.setdefault("rota", {}).setdefault(boss, {}).__setitem__(c, nome))
    return nome


def utamo_sempre(b, c, nome, sempre=True, desligar_haste=False, limite=None):
    """ED e MS: Magic shield <= 100% onde há hitkill/boss; HP <= limite (padrão 90%) na caçada segura."""
    import escudo                       # importado aqui: escudo usa o bosses
    p = b.abas[c]
    ok = escudo.arrumar(p, nome, sempre, desligar_haste=desligar_haste, limite=limite)
    k.usar(p, "Default")                # reescolher faz a barra em uso receber o que foi salvo
    k.usar(p, nome)
    if ok:
        try:                            # só anotação: falhar aqui não quer dizer escudo errado (ERROS.md, 19/12, arquivo em uso)
            cofre.anotar_codigo(p, c, nome)
        except Exception as erro:
            b.log(f"AVISO: {c}: não anotei o código de {nome}: {erro}")
    return ok


OUVIR = r"""(() => { const log = document.querySelector('.chat-combat-log'), botao = document.querySelector('.chat-filter-button');
  if (!log || !botao) return 'sem registro de combate';
  const aba = document.querySelector('.chat-tab-combat');       // com a aba fechada o jogo nao anota nada
  if (aba?.hidden) { document.querySelector('.chat-tab-add')?.click();
    [...document.querySelectorAll('.context-menu button, .context-menu [role^=menuitem]')].find(e => /combat/i.test(e.innerText))?.click(); }
  if (aba?.hidden) return 'a aba de Combate esta fechada';
  botao.click(); const ligados = [];
  for (const l of document.querySelectorAll('.combat-filter-menu label')) { const c = l.querySelector('input');
    if (/^(ações|dano|actions|damage)$/i.test(l.innerText.replace(/[^\p{L}]/gu, '')) && !c.checked) { c.click(); ligados.push(l.innerText); } }
  botao.click();
  window.__ouvido?.observer.disconnect();
  const linhas = [], observer = new MutationObserver(ms => { for (const m of ms) for (const n of m.addedNodes) {
    const t = n.querySelector?.('.combat-text'); if (t && linhas.length < 40000) linhas.push([Math.round(performance.now()), t.textContent, t.style.color]); } });
  observer.observe(log, {childList: true});
  window.__ouvido = {linhas, observer, ligados}; return 'ok'; })()"""
COLHER = r"""(() => { const o = window.__ouvido; if (!o) return [];
  o.observer.disconnect(); const botao = document.querySelector('.chat-filter-button'); botao.click();
  for (const l of document.querySelectorAll('.combat-filter-menu label')) if (o.ligados.includes(l.innerText)) l.querySelector('input').click();
  botao.click(); delete window.__ouvido; return o.linhas; })()"""


ESPIAR = "window.__ouvido ? window.__ouvido.linhas : []"          # lê sem parar de anotar
ADAPTAR_A_CADA = 6      # segundos entre uma conferida e outra no registro, durante a luta


def variantes(c, barra):
    """{elemento: barra sem ele}, para trocar na luta. A runa do fim fica; magos e RP com dois elementos ou mais."""
    de = {n: e for n, _, e in MAGIAS.get(c, [])}
    usados = {de[n] for n in barra[:-1] if n in de}
    if c == "EK" or len(usados) < 2:
        return {}
    return {e: [n for n in barra[:-1] if de.get(n) != e] + [barra[-1]] for e in usados}


def adaptar(b, boss, chefe):
    """Lê o registro, decide elemento de magos e RP e a espada do knight, e troca na hora (ver adaptar.py)."""
    import adaptar as ad
    linhas = {c: p.js(ESPIAR) or [] for c, p in b.abas.items()}
    conhecidos = json.loads((AQUI / "bosses.json").read_text(encoding="utf-8"))["monstros"]
    analise = ad.analisar(linhas, conhecidos, arquivo_seguro.ler(TESTE, {}).get("base"), boss if chefe else None)
    if not analise:
        return
    prontos = getattr(b, "variantes", {})
    sugestao = {c: f"sem {e}" if e else "manter" for c, e in ad.decidir(analise, prontos).items()}
    fora = ad.ruins(analise)                                  # o modelo só escolhe entre o que passou do corte
    opcoes = {c: ["manter"] + [f"sem {e}" for e in por if e in fora] for c, por in prontos.items()}
    arma_do_dono = any(manual.categoria(n) == "Arma" for n in manual.escolha(boss, "EK").get("itens", []))
    troca_arma = tipo_arma_ek() == "sword" and "EK" in b.abas and not arma_do_dono
    if troca_arma:
        atual = b.arma_ek or ARMA_PADRAO["EK"]
        sugestao["arma EK"] = ad.arma_ek(analise, ESPADAS, atual)
        opcoes["arma EK"] = [a for a in [*ESPADAS, ad.ESPADA_FISICA] if a not in b.armas_sem]
    chave = (chefe, tuple(ad.ruins(analise)), sugestao.get("arma EK"))
    escolha = b.consulta.escolha(chave, analise, opcoes, sugestao, b.log)
    imunes = {e for e, (pct, n) in analise.items() if pct == 0 and n >= ad.MOMENTOS}
    normal = conjuntos_da_fase(b, boss, chefe)
    for c, por_elemento in prontos.items():
        e = str(escolha.get(c, "manter")).removeprefix("sem ")
        obrigatorio = next((x for x in sorted(imunes) if x in por_elemento), None)     # imune nunca fica
        e = obrigatorio or (e if e in por_elemento and e in fora else None)
        nome = conjunto_com_utamo(b, c, por_elemento[e] if e else normal[c], chefe)
        if not nome or nome == b.ajuste.get(c, normal[c]):
            continue
        if k.usar(b.abas[c], nome):
            b.ajuste[c] = nome
            motivo = f"{e} rende {analise[e][0]}%" if e in analise else "voltou a render"
            b.log(f"{boss}: {motivo}; {c} troca para '{nome}'")
    arma = escolha.get("arma EK")
    if troca_arma and arma and arma != (b.arma_ek or ARMA_PADRAO["EK"]):
        equipar(b, "EK", arma)
        if inv_motor.esta_equipado(b.abas["EK"], arma):
            b.arma_ek = arma
            b.log(f"{boss}: knight troca para {arma} pelo dano")
        else:
            b.armas_sem.add(arma)


def ouvir_golpes(b, boss):
    for c, p in b.abas.items():
        r = p.js(OUVIR)
        if r != "ok":
            b.log(f"AVISO: {c}: teste de elementos: {r}")


def encerrar_escuta(b, boss):
    """Fora do teste: devolve o filtro do registro como estava e guarda as imunidades do boss para a próxima."""
    import resist
    linhas = {c: p.js(COLHER) or [] for c, p in b.abas.items()}
    dano_medido.registrar(linhas, boss)
    vistos = [g for c, ls in linhas.items() for g in resist.golpes(ls, c)]
    nulos = resist.imunes(vistos, {boss.lower()}, 3)
    if nulos:
        resist.anotar(boss, dict.fromkeys(nulos, 0))
        b.log(f"{boss}: imune a {', '.join(sorted(nulos))}; anotado")


def colher_golpes(b, boss):
    """Lê o que o registro de Combate anotou, calcula as resistências e guarda no banco (múltiplos de 5)."""
    import resist
    linhas = {c: p.js(COLHER) or [] for c, p in b.abas.items()}
    dano_medido.registrar(linhas, boss)
    novos = []
    for c, ls in linhas.items():
        horas: list = []
        novos += resist.nivelar(resist.golpes(ls, c, horas=horas), horas, boss)
    dados = json.loads((AQUI / "bosses.json").read_text(encoding="utf-8"))
    guardado = arquivo_seguro.ler(TESTE, {})
    teste = guardado.setdefault("bosses", {}).setdefault(boss, {"lutas": 0, "golpes": []})
    teste["lutas"] += 1
    teste["golpes"] = (teste["golpes"] + [list(g) for g in novos])[-20000:]
    medidas, guardado["base"] = resist.medir(teste["golpes"], dados["monstros"], guardado.get("base"))
    arquivo_seguro.gravar(TESTE, guardado)
    for alvo, m in medidas.items():
        resist.anotar(boss if alvo.lower() == boss.lower() else alvo, m)
    with arquivo_seguro.travado(AQUI / "bosses.json"):        # os monstros do caminho passam a constar do boss
        atual = json.loads((AQUI / "bosses.json").read_text(encoding="utf-8"))
        caminho = atual["bosses"].setdefault(boss, [])
        caminho += [m for m in resist.vistos(teste["golpes"], boss, atual["monstros"]) if m not in caminho]
        arquivo_seguro.gravar(AQUI / "bosses.json", atual)
    do_boss = next((m for a, m in medidas.items() if a.lower() == boss.lower()), {})
    b.log(f"{boss}: teste de elementos, luta {teste['lutas']}: {len(novos)} golpes; medido no boss: "
          + (", ".join(f"{e} {v}%" for e, v in do_boss.items()) or "nada ainda"))
    if novos:           # uma luta lida basta (dono, 22/12); marcar de novo na janela faz o teste outra vez
        escolha = escolha_do_dono()
        escolha["testar"] = [n for n in escolha.get("testar", []) if n != boss]
        arquivo_seguro.gravar(AQUI / "conhecimento" / "bosses_escolha.json", escolha)
        b.log(f"{boss}: teste de elementos concluído")


def vestir_manual(b, boss):
    """Itens que o dono marcou para este boss (janela Bosses): valem por cima do automático. Anota o que sai."""
    b.devolver = []
    for c in CHARS:
        for nome in manual.escolha(boss, c).get("itens", []):
            saiu = b.tentar(f"item escolhido do {c}", equipar, b, c, nome)
            b.devolver += [(c, n) for n in saiu or ()]
            if not inv_motor.esta_equipado(b.abas[c], nome):
                b.log(f"AVISO: {boss}: {c}: não consegui vestir {nome} (está na Bolsa?)")


def devolver_vestidos(b):
    """Depois da luta volta o que estava vestido antes dos itens do dono."""
    for c, nome in getattr(b, "devolver", []):
        b.tentar(f"devolver {nome} ao {c}", equipar, b, c, nome)
    b.devolver = []


def preparar_boss(b, boss):
    """Só a arma muda a cada boss; conjunto e Bosstiary ficam salvos no jogo depois da primeira vez."""
    if not conhecidas(boss):     # sem isso o bot tratava o mapa como neutro e usava fogo em mapa de fogo
        raise RuntimeError("sem resistências dos monstros cadastradas: não entro (rodar fraquezas.py)")
    pl = plano(boss)
    b.plano_atual = (boss, pl)      # o plano não muda no meio da luta, mesmo que o banco mude
    import adaptar as ad
    b.variantes, b.armas_sem, b.consulta = {}, set(), ad.Consulta()
    ad.aquecer()
    b.arma_ek = pl["armas"].get("EK") or None
    b.utamo_ok = {}                 # REGRA: ED e MS nunca ficam sem Utamo Vita; só conjuntos verificados aqui valem
    b.log(f"{boss}: armas {pl['armas']}")
    for c in CHARS:
        p = b.abas[c]
        fechar_janelas(p)
        b.tentar(f"aviso no {c}", bloquear, p)
        if c in pl["armas"]:
            equipar(b, c, pl["armas"][c])
        guardado = None if em_teste(boss) else receita(boss, c)     # no teste vale o arsenal, não a receita
        if not guardado and cofre.ler()["boss"].get(boss, {}).get(c):
            b.log(f"{c}: receita antiga de {boss} descartada (elemento resistido ou pior que outro); recalculo o conjunto")
        if guardado and all(cofre.disponivel(p, c, n) for n in guardado):
            caminho, luta = guardado
            b.log(f"{c}: usando o que já venceu {boss}: {caminho} / {luta}")
            mudar_salvos(lambda d: d.setdefault("rota", {}).setdefault(boss, {}).__setitem__(c, caminho))
        else:
            luta = garantir_conjunto(b, c, pl["barras"][c]) if c in pl["barras"] else "Bosses"
            if c == "EK" and not sem_area(boss):
                caminho = garantir_conjunto(b, c, ek_multi())
                mudar_salvos(lambda d: d.setdefault("rota", {}).setdefault(boss, {}).__setitem__(c, caminho))
            elif pl["caminho"][c] not in ("Bosses", "B EK area"):
                caminho = rota(b, c, boss, pl["caminho"][c])
            else:
                caminho = "Bosses" if sem_area(boss) else luta      # no caminho a área continua valendo
                mudar_salvos(lambda d: d.setdefault("rota", {}).setdefault(boss, {}).__setitem__(c, caminho))
        k.fechar(p)
        if c == CHARS[-1]:
            proteger(b, boss)
            vestir_manual(b, boss)
        if c in ("ED", "MS"):
            for nome in {luta, caminho}:
                if not utamo_sempre(b, c, nome, True, desligar_haste=(nome == luta)):
                    raise RuntimeError(f"{c}: Magic Shield não ficou configurado em {nome}: não entro")
            b.utamo_ok[c] = {"luta": luta, "caminho": caminho}
        for e, barra in variantes(c, pl["barras"].get(c, [""])).items():    # prontos antes: na luta só troca
            nome = garantir_conjunto(b, c, barra)
            if nome == "Bosses":
                continue
            if c in ("ED", "MS"):
                if not utamo_sempre(b, c, nome, True, desligar_haste=True):
                    b.log(f"AVISO: {c}: '{nome}' sem Magic Shield: não uso na troca")
                    continue
                b.utamo_ok[c][f"sem {e}"] = nome
            b.variantes.setdefault(c, {})[e] = nome
        for nome in (luta, caminho):                      # anota o código para a próxima vez
            if nome not in cofre.ler()["codigos"].get(c, {}) and k.usar(p, nome):
                cofre.anotar_codigo(p, c, nome)
        if not k.usar(p, caminho):   # entra com o conjunto de área; o de boss é trocado quando ele aparece
            b.log(f"AVISO: {c}: não selecionei o conjunto {caminho}")
        if salvos()["bosstiary"].get(c, {}).get(boss) != [caminho, luta]:
            bosstiary(b, c, boss, caminho, luta)

def lista_de_bosses(p):
    """Abre a lista. Uma sala que sobrou esconde a lista, então sai dela antes."""
    fechar_janelas(p)
    p.js("document.querySelector('#nav-start-hunt').click()")
    time.sleep(2)
    for _ in range(4):                       # a janela pode demorar a desenhar em aba escondida
        if "Sair da sala" not in p.js(TELA):
            break
        p.js(BOTAO % json.dumps("Sair da sala"))
        time.sleep(2)
    p.js(BOTAO % json.dumps("Voltar para os bosses"))
    p.js(BOTAO % json.dumps("^Bosses$"))
    time.sleep(1.5)


def disponivel(b, boss):
    """Olha a tela do boss antes de preparar qualquer coisa."""
    p = b.abas["EK"]
    lista_de_bosses(p)
    if not p.js(ABRIR_BOSS % json.dumps(boss)):
        b.log(f"{boss}: não está na lista")
        return False
    time.sleep(1.5)
    tela = p.js(TELA)
    b.tentar("loot do boss", lutas.anotar_loot, p, boss)       # a tela já está aberta: só lê
    b.tentar("figura do boss", lutas.figura_animada, p, boss)
    pode = "Entrada diária Disponível" in tela
    if not pode:
        motivo = "já feito hoje" if "Já utilizada" in tela else tela[:160]
        b.log(f"{boss}: pulei ({motivo})")
    fechar_janelas(p)
    return pode


def abrir_sala(b, boss):
    """True com a luta começada. False se o boss não está disponível ou a sala não fechou os quatro."""
    p = b.abas["EK"]
    lista_de_bosses(p)
    if not p.js(ABRIR_BOSS % json.dumps(boss)):
        b.log(f"{boss}: não está na lista")
        return False
    time.sleep(2)
    p.js("(() => { const c = [...document.querySelectorAll('.hunt-window input[type=checkbox]')].find(e => e.getBoundingClientRect().width); if (c && !c.checked) c.click(); })()")
    if not p.js(BOTAO % json.dumps("^Abrir uma sala$")):
        b.log(f"{boss}: indisponível ({p.js(TELA)[:220]})")
        return False
    b.aceitar(10)
    tela = p.js(TELA)
    if "Prontos 4/4" not in tela:
        b.log(f"{boss}: a sala não ficou com os quatro prontos ({tela[:260]})")
        p.js(BOTAO % json.dumps("Sair da sala"))
        return False
    if not p.js(BOTAO % json.dumps("^Começar \\(")):
        b.log(f"{boss}: sem botão Começar")
        return False
    time.sleep(2)
    if not p.js(BOTAO % json.dumps("^Começar$")):
        b.log(f"{boss}: a confirmação não apareceu")
        return False
    b.aceitar(8)
    b.alvos()
    return True


def desistir(b):
    """Todos saem. Quem está vivo confirma a desistência; quem morreu sai da tela de morte sem pagar."""
    for c in CHARS:
        p = b.abas[c]
        if not p.js(VIDA)["morto"]:
            p.js(BOTAO % json.dumps("DESISTIR DO BOSS"))
            time.sleep(0.5)
            p.js(hunt.SAIR_DA_MORTE)
    time.sleep(3)
    for _ in range(3):
        for c in CHARS:
            b.abas[c].js(hunt.SAIR_DA_MORTE)
        time.sleep(3)


def conjuntos_da_fase(b, boss, chefe):
    """No caminho são muitos monstros: conjunto de área. Com o boss na tela: o conjunto feito para ele."""
    guardado_do_boss = getattr(b, "plano_atual", None)
    pl = guardado_do_boss[1] if guardado_do_boss and guardado_do_boss[0] == boss else plano(boss)
    saida = {}
    for c in CHARS:
        nome = salvos().get("rota", {}).get(boss, {}).get(c) or pl["caminho"][c]
        if chefe:
            guardado = receita(boss, c)
            nome = guardado[1] if guardado else nome_do_conjunto(c, pl["barras"][c]) if c in pl["barras"] else "Bosses"
        if em_teste(boss) and not sem_area(boss) and c != "EK" and c in pl["barras"]:        # no teste vale o arsenal no caminho e no boss
            nome = nome_do_conjunto(c, pl["barras"][c])
        saida[c] = nome
    return saida


def conjunto_com_utamo(b, c, nome, chefe):
    """REGRA (dono, 19/12): ED e MS jamais lutam num conjunto sem Utamo Vita verificado."""
    ok = getattr(b, "utamo_ok", {}).get(c)
    if c not in ("ED", "MS"):
        return nome
    if not ok:
        return None                      # sem verificação, não troca: fica no conjunto atual
    if nome in ok.values():
        return nome
    seguro = ok["luta" if chefe else "caminho"]
    b.log(f"AVISO: {c}: conjunto {nome} sem Utamo verificado; uso {seguro}")
    return seguro


def trocar_conjuntos(b, boss, chefe):
    for c, nome in conjuntos_da_fase(b, boss, chefe).items():
        nome = conjunto_com_utamo(b, c, nome, chefe)
        if nome is None:
            b.log(f"AVISO: {c}: Utamo não verificado, mantenho o conjunto atual")
            continue
        if k.usar(b.abas[c], nome):
            continue
        if c in ("ED", "MS") or not k.usar(b.abas[c], "Bosses"):    # nunca cai no 'Bosses' genérico nos magos
            b.log(f"AVISO: {c}: não selecionei o conjunto {nome}")
    b.log(f"{boss}: {'boss na tela' if chefe else 'no caminho'}, conjuntos {conjuntos_da_fase(b, boss, chefe)}")


def niveis(b):
    return {c: b.abas[c].js("(document.body.innerText.match(/LV\\s*(\\d+)/i)||[])[1]||null") for c in CHARS}


ESSENCIAIS = ("EK", "ED")     # morreu um destes: todos saem. Nunca sair por vida baixa (dono, 18/12)


class MicroBoss:
    """Micro em tempo real (dono, 21/12): ED/MS levando pancada do boss saem de perto e voltam a seguir o EK depois.

    Liga em config.json -> "micro_boss": {"ligado": true}. Desligado por padrão: ainda não foi provado num boss.
    Sinal: a vida ou o escudo (Magic Shield) do mago caiu `queda` pontos (%) entre duas leituras: com o escudo de pé
    a vida não mexe. Volta ao EK depois de `volta` s sem queda.
    """

    def __init__(self, cfg=None):
        cfg = (cfg or {}).get("micro_boss", {})
        self.ligado = bool(cfg.get("ligado", False))
        self.chars = tuple(cfg.get("chars", ("ED", "MS")))
        self.queda = cfg.get("queda_pct", 12)
        self.volta = cfg.get("volta_s", 6)
        self.hp = {}
        self.escudo = {}
        self.longe = {}          # char -> instante da última queda

    def atualizar(self, estados, agora=None):
        """estados: {char: {"hp", "escudo", "luta", "chefe", "morto"}}. Devolve o conjunto de chars que devem ficar longe do boss."""
        agora = time.time() if agora is None else agora
        if not self.ligado:
            return set()
        for c in self.chars:
            v = estados.get(c) or {}
            hp = v.get("hp")
            if not v.get("chefe") or v.get("morto") or hp is None:
                self.longe.pop(c, None)
                self.hp.pop(c, None)
                self.escudo.pop(c, None)
                continue
            for guardado, atual in ((self.hp, hp), (self.escudo, v.get("escudo"))):
                antes = guardado.get(c)
                if antes is not None and atual is not None and antes - atual >= self.queda:
                    self.longe[c] = agora
                guardado[c] = atual
            if c in self.longe and agora - self.longe[c] > self.volta:
                del self.longe[c]
        return set(self.longe)


def lutar(b, boss, minima=None):
    """'fim' com a tela de fim vista, 'incerto' sem ela, 'morte' se o EK ou o ED caiu (aí todos saem)."""
    inicio = ultimo = time.time()
    sem_luta = 0
    viu_luta = False          # uma tela final velha da luta anterior não encerra esta
    fase = None
    resultado = "incerto"
    s = {}
    avisados = set()          # RP ou MS mortos: a luta continua
    sem_utamo: dict[str, int] = {}
    b.ratear()
    micro = MicroBoss(b.cfg)
    if sem_area(boss):
        micro.ligado = False        # a mira fica no boss a luta toda: os magos não trocam de alvo
    b.distanciando = set()
    b.so_boss = False
    b.ajuste, adaptado = {}, 0
    # passados 31 min só continua enquanto há luta: nunca deixa uma luta sem vigia
    while time.time() - inicio < 31 * 60 or any(v["luta"] and not v["fim"] for v in s.values()):
        s = {c: b.abas[c].js(VIDA) for c in CHARS}
        if micro.ligado:
            for c in micro.chars:
                atual, maximo = defesa_motor.ler_shield_hud(b.abas[c]) if s[c]["chefe"] else (None, None)
                s[c]["escudo"] = round(100 * atual / maximo) if atual is not None and maximo else None
        novos = micro.atualizar(s)
        if novos != b.distanciando:
            if novos - b.distanciando:
                b.log(f"{boss}: {', '.join(sorted(novos - b.distanciando))} apanhando do boss: mirando o boss para se afastar (kite)")
            if b.distanciando - novos:
                b.log(f"{boss}: {', '.join(sorted(b.distanciando - novos))} fora de perigo: volta a seguir o EK")
            b.distanciando = novos
        b.alvos()          # cada conjunto guarda o seu alvo: trocar de conjunto desfaz o "seguir o EK"
        for c, v in s.items():
            if minima is not None and v["luta"] and v["hp"] is not None:
                minima[c] = min(v["hp"], minima.get(c, 100))
        for c in ("ED", "MS"):                 # vigia do Utamo: sem a linha 'Magic shield' no HUD, reaplica o conjunto verificado
            if s[c]["luta"] and not s[c]["morto"]:
                sem_utamo[c] = sem_utamo.get(c, 0) + 1 if defesa_motor.ler_shield_hud(b.abas[c])[0] is None else 0
                if sem_utamo[c] == 4:
                    seguro = b.ajuste.get(c) or getattr(b, "utamo_ok", {}).get(c, {}).get("luta" if fase else "caminho")
                    b.log(f"AVISO: {boss}: {c} sem Utamo no HUD; reaplicando {seguro}")
                    if seguro:
                        k.usar(b.abas[c], seguro)
        chefe = any(v["chefe"] for v in s.values())
        if chefe != fase and any(v["luta"] for v in s.values()):
            fase = chefe
            b.ajuste = {}                                      # o boss pode ter outra imunidade: decide de novo
            trocar_conjuntos(b, boss, chefe)
            b.so_boss = b.so_boss or (chefe and sem_area(boss))     # visto o boss, ninguém volta a mirar outra coisa
            b.alvos()
        if time.time() - adaptado >= ADAPTAR_A_CADA and any(v["luta"] for v in s.values()):
            adaptado = time.time()
            b.tentar("adaptar os elementos", adaptar, b, boss, chefe)
        caidos = [c for c, v in s.items() if v["morto"] or (v["luta"] and v["hp"] == 0)]
        # Dono, 18/12: só sai se o EK (tanque) ou o ED (cura) morrer; sem eles o boss falha e os outros morrem.
        if any(c in ESSENCIAIS for c in caidos):
            b.log(f"{boss}: MORREU {', '.join(caidos)}; sem EK ou ED, todos saem")
            desistir(b)
            return "morte"
        for c in caidos:
            if c not in avisados:
                avisados.add(c)
                b.log(f"{boss}: MORREU {c}; EK e ED vivos, seguem lutando")
        viu_luta = viu_luta or all(v["luta"] for v in s.values())
        if viu_luta and any(v["fim"] for v in s.values()):
            resultado = "fim"
            break
        sem_luta = 0 if any(v["luta"] for v in s.values()) else sem_luta + 1
        if sem_luta >= 8:
            break
        if time.time() - ultimo >= 45:
            ultimo = time.time()
            partes = []
            for c, v in s.items():
                sh = ""
                if c in ("ED", "MS"):
                    cur, mx = defesa_motor.ler_shield_hud(b.abas[c])
                    if cur is not None and mx is not None:
                        sh = f" sh{cur}/{mx}"
                partes.append(f"{c} hp{v['hp']} mp{v['mana']}{sh}")
            b.log(f"{boss}: " + "  ".join(partes))
        time.sleep(0.7 if micro.ligado else 1.5)
    b.distanciando = set()
    b.so_boss = False
    time.sleep(3)
    return resultado

def recolher(b, boss):
    """Lê a recompensa, volta à cidade e passa os drops do boss para a Bolsa. Devolve False se alguém perdeu."""
    nomes = {}
    perdeu = False
    for c in CHARS:
        r = b.abas[c].js(RECOMPENSA)
        linhas = [re.sub(r"^\d+\s*x?\s+", "", l.strip()).lower() for l in r["texto"].split("\n")]
        nomes[c] = {l for l in linhas if l and not l.isdigit() and not l.startswith("nenhum")}
        perdeu = perdeu or r["fim"] == "perdido"
        b.log(f"{boss}: {c}: {r['fim'] or '?'}: {' / '.join(r['texto'].split(chr(10))) or 'sem recompensa'}")
    for _ in range(3):
        for c in CHARS:
            b.abas[c].js(BOTAO % json.dumps("^Continuar$"))
        time.sleep(3)
    antes = getattr(b, "mochila_antes", None) or {}
    b.saques = {}                       # char -> {item: quantidade}; só entra quem deu para ler
    for c in CHARS:
        depois = raros.mochila(b.abas[c])
        if (depois is not None and antes.get(c) is not None) or nomes[c]:
            ganho = {n: q - (antes.get(c) or {}).get(n, 0) for n, q in (depois or {}).items() if antes.get(c) is not None and q > antes[c].get(n, 0)}
            b.saques[c] = {n: ganho.get(n, 1) for n in (set(ganho) | nomes[c]) - raros.MOEDAS}
        if depois is not None and antes.get(c) is not None:      # o que aumentou na Mochila durante o boss é drop dele
            novos = {n for n, q in depois.items() if q > antes[c].get(n, 0)} - raros.MOEDAS
            if novos - nomes[c]:
                b.log(f"{boss}: {c}: drops achados pela Mochila: {', '.join(sorted(novos - nomes[c]))}")
            nomes[c] |= novos
        if nomes[c]:
            b.tentar(f"drops do {c}", guardar_drops, b, c, boss, nomes[c])
    b.mochila_antes = None
    b.log(f"{boss}: vencido; drops registrados para a janela de itens raros" if not perdeu else f"{boss}: terminou sem vitória")
    return not perdeu


def guardar_drops(b, c, boss, nomes):
    """Equipamento de boss vai para o DP pelo despacho; o resto (tokens, chaves) fica na Bolsa. Tudo entra na lista."""
    p = b.abas[c]
    b.tentar("ícones", raros.salvar_icones, p, set(nomes))
    nomes = set(nomes) - raros.a_vender(b.cfg) - raros.MOEDAS     # o que é para vender fica na Mochila e não entra na lista
    itens = [i for i in raros.lidos(p) if i["nome"] in nomes]
    calados = raros.no_depot(b.cfg)                              # material de imbuement também segue para o depot
    pecas = {i["nome"] for i in itens if raros.e_equipamento(i) or i["nome"] in calados}
    if pecas:
        raros.separar(p, c, set(), de_boss=pecas, log=b.log)
    outros = nomes - pecas
    # Dono (20/12): para a Bolsa só vão os favoritos (botão de favoritar no Hub). O resto fica na Mochila e o despacho
    # resolve (vender ou Depot, como já está marcado no jogo); antes o bot enchia a Bolsa de drop inútil de boss.
    favs = {n.lower() for n in raros.favoritos()}
    para_bolsa = {n for n in outros if n in favs}
    for movido in guardar(p, para_bolsa) if para_bolsa else []:
        b.log(f"{c}: Mochila -> Bolsa (favorito): {movido}")
    for nome in para_bolsa:
        raros.anotar(c, nome, next((i["qtd"] for i in itens if i["nome"] == nome), 1),
                     next((i["valor"] for i in itens if i["nome"] == nome), 0), boss, "Bolsa")


def soltar_presos(b):
    """Depois de uma luta uma aba escondida pode ficar parada na tela antiga: só ela é recarregada."""
    presos = lambda: [c for c, e in b.estados().items() if e["cacando"]]
    if presos():
        time.sleep(20)
    if presos():
        if any(b.abas[c].js(VIDA)["luta"] for c in presos()):
            desistir(b)
        if presos():
            b.log(f"tela parada em {', '.join(presos())}: recarregando só essa(s) conta(s)")
            b.recarregar(presos())
        b.formar_party()                                 # não faz nada se o grupo está completo
    return not presos()


def despachar_loot(b):
    """Vende o que sobrou na Mochila; consumíveis, raros e drops de boss são separados antes."""
    for c in CHARS:
        p = b.abas[c]
        fechar_janelas(p)
        r = b.tentar(f"despacho do {c}", despachar, p) if b.pode_despachar(c) else None
        if r:
            b.log(f"{c}: despacho: {r}")
        time.sleep(1)


def ler_lista(b):
    """Nome -> situação de cada boss, como o jogo mostra na lista ("Disponível", "Disponível de novo em 5h10"...)."""
    p = b.abas["EK"]
    lista_de_bosses(p)
    linhas = p.js(r"""[...document.querySelectorAll('button.daily-strip')].filter(e => e.getBoundingClientRect().width)
      .map(e => e.innerText.split('\n').map(s => s.trim()).filter(Boolean))""") or []
    fechar_janelas(p)
    lista = {l[0].replace("BOOSTADO", "").strip(): l[1] for l in linhas if len(l) > 1}
    if len(lista) > 20:                                             # a ordem da tela vale para a janela do Hub
        arquivo_seguro.gravar(AQUI / "conhecimento" / "bosses_ordem_jogo.json", list(lista))
    return lista


def mortes_do_dia():
    """Bosses em que alguém morreu hoje: não volta neles até amanhã, mas os outros continuam."""
    try:
        d = json.loads(MORTES_DO_DIA.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return []
    return d.get("bosses", []) if d.get("dia") == time.strftime("%d/%m") else []


def registrar_morte(boss):
    lista = mortes_do_dia() + [boss]
    MORTES_DO_DIA.write_text(json.dumps({"dia": time.strftime("%d/%m"), "bosses": lista}, ensure_ascii=False), encoding="utf-8")
    return len(lista)


def liberados(b, lista):
    pular = b.cfg.get("bosses_pular", []) + escolha_do_dono().get("pular", []) + mortes_do_dia()
    return [n for n in BOSSES if lista.get(n) == "Disponível" and n not in pular and conhecidas(n)]   # sem fraqueza não entra nem volta por ele


def proxima_rotacao(lista, sobraram, morreu, agora=None):
    """Quando vale a pena olhar os bosses de novo. Morte encerra o dia; boss que sobrou é tentado em 1 hora."""
    agora = agora or time.time()
    if not lista:                                    # não consegui ler a lista: tenta logo de novo
        return agora + 600
    if sobraram and not morreu:
        return agora + 3600
    esperas = []
    for nome in BOSSES:
        m = re.search(r"Disponível de novo em (?:(\d+)\s*h)?\s*(\d+)?", lista.get(nome, ""))
        if m and (m[1] or m[2]):
            esperas.append(int(m[1] or 0) * 3600 + int(m[2] or 0) * 60)
    if esperas:
        return agora + min(esperas) + 180            # folga: o relógio da lista é arredondado
    t = time.localtime(agora)                        # sem relógio na lista: a rotação vira à meia-noite
    return time.mktime((t.tm_year, t.tm_mon, t.tm_mday + 1, 0, 5, 0, 0, 0, -1))


def agendar(lista, sobraram, morreu):
    proxima = proxima_rotacao(lista, sobraram, morreu)
    ESTADO.write_text(json.dumps({"ultima_rodada": time.time(), "proxima": proxima}), encoding="utf-8")
    return time.strftime("%d/%m %H:%M", time.localtime(proxima))


def imbuements_do_boss(b, boss):
    """Imbuements que o dono pediu para este boss (janela Imbuements). Só preenche espaço vazio."""
    if getattr(b, "alvo_imbu", None) is None:
        return
    armas = plano(boss).get("armas", {})
    for c in CHARS:
        if not escolha_imbu.do_dono(c, "boss", boss):
            continue
        b.alvo_imbu[c] = ("boss", boss)
        try:
            b.tentar(f"imbuements do {c} para {boss}", b.imbuements, c, False, armas.get(c))
            faltam = b.imbuement_faltando(c, armas.get(c))
            if faltam:
                b.log(f"AVISO: {boss}: {c} entra sem o imbuement {', '.join(faltam)}")
        finally:
            b.alvo_imbu.pop(c, None)


def estrelas(b, boss, quanto):
    """Liga (quanto = {char: n}) ou zera (n = 0) a estrela do boss. Devolve os chars que ficaram como pedido."""
    certos = []
    for c, n in quanto.items():
        p = b.abas[c]
        fechar_janelas(p)
        p.js("document.querySelector('#nav-cyclopedia').click()")
        time.sleep(1.5)
        p.js("[...document.querySelectorAll('.cyclopedia-window button')].find(e => /^bosstiary$/i.test(e.innerText.trim()))?.click()")
        time.sleep(1.5)
        erro = lutas.por_estrela(p, boss, n)
        fechar_janelas(p)
        if erro:
            b.log(f"AVISO: {c}: estrela de {boss}: {erro}")
        else:
            certos.append(c)
            b.log(f"{c}: {boss}: {'★' * n if n else 'sem estrela'} (conferido)")
    return certos


def ler_estrelas_liberadas(b):
    """Abre o Bosstiary de cada char e anota o que está liberado (a janela Bosses só deixa marcar isso)."""
    for c, p in b.abas.items():
        fechar_janelas(p)
        p.js("document.querySelector('#nav-cyclopedia').click()")
        time.sleep(1.5)
        p.js("[...document.querySelectorAll('.cyclopedia-window button')].find(e => /^bosstiary$/i.test(e.innerText.trim()))?.click()")
        time.sleep(1.5)
        lutas.anotar_liberadas(p, c)
        fechar_janelas(p)


REQUISITOS = AQUI / "conhecimento" / "bosses_requisitos.json"
TELA_DO_BOSS = r"""(() => { const w = [...document.querySelectorAll('.adventure-window')].find(e => e.getBoundingClientRect().width);
  return w ? w.innerText : ''; })()"""


def ler_requisitos(b):
    """Uma vez por dia: anota o "Antes de partir" de cada boss em cada char (a janela Bosses diz por que está bloqueado)."""
    if REQUISITOS.exists() and time.time() - REQUISITOS.stat().st_mtime < 86400:
        return
    nomes = arquivo_seguro.ler(AQUI / "conhecimento" / "bosses_jogo.json", [])
    lidos = arquivo_seguro.ler(REQUISITOS, {})
    for c, p in b.abas.items():
        lista_de_bosses(p)
        for n in nomes:
            if not p.js(ABRIR_BOSS % json.dumps(n)):
                continue
            for _ in range(10):
                time.sleep(0.25)
                t = p.js(TELA_DO_BOSS) or ""
                if "Antes de partir" in t and n in t:
                    lidos.setdefault(c, {})[n] = [l.strip() for l in t.split("\n") if l.strip()]
                    break
            p.js(BOTAO % json.dumps("Voltar para os bosses"))
            time.sleep(0.4)
        fechar_janelas(p)
    arquivo_seguro.gravar(REQUISITOS, lidos)


def zerar_estrelas_pendentes(b):
    """Desliga o que o bot ligou: a estrela cobra pontos e gold em toda run."""
    dados = arquivo_seguro.ler(lutas.ESTRELAS, {})
    for boss, chars in list(dados.get("ligadas", {}).items()):
        certos = b.tentar(f"desligar estrela de {boss}", estrelas, b, boss, {c: 0 for c in chars}) or []
        anotar_ligadas(boss, [c for c in chars if c not in certos])


def anotar_ligadas(boss, chars):
    with arquivo_seguro.travado(lutas.ESTRELAS):
        dados = arquivo_seguro.ler(lutas.ESTRELAS, {})
        ligadas = dados.setdefault("ligadas", {})
        if chars:
            ligadas[boss] = chars
        else:
            ligadas.pop(boss, None)
        arquivo_seguro.gravar(lutas.ESTRELAS, dados)


def rodar(b, quais=None):
    """Roda os bosses; enquanto isso o Hub não recarrega tela nenhuma (ocupado.flag)."""
    OCUPADO.parent.mkdir(exist_ok=True)
    OCUPADO.write_text("bosses", encoding="utf-8")
    try:
        rodada(b, quais)
    finally:
        OCUPADO.unlink(missing_ok=True)


def ordenar(fila, ordem, ultimos):
    """A ordem que o dono montou na janela de Bosses; o que não está nela vai depois, com os de "por último" no fim."""
    def chave(x):
        if x in ordem:
            return (0, ordem.index(x))
        return (1, ultimos.index(x) + 1 if x in ultimos else 0)
    return sorted(fila, key=chave)


def rodada(b, quais=None):
    """Faz os bosses disponíveis. Para se alguém ficar sem as 7 bless."""
    if any(e["cacando"] for e in b.estados().values()):
        b.voltar_para_cidade("hora dos bosses")
    b.fechar_popups()
    fila = []
    if not quais:
        lista = ler_lista(b)
        ultimos = b.cfg.get("bosses_por_ultimo", ["Jaul"])     # onde já houve morte fica para o fim
        ordem = escolha_do_dono().get("ordem") or [n for n in lista if n not in ultimos]   # sem escolha: a ordem do jogo
        fila = ordenar(liberados(b, lista), ordem, ultimos)
        sem = [n for n in BOSSES if lista.get(n) == "Disponível" and not conhecidas(n)]
        if sem:
            b.log(f"AVISO: {', '.join(sem)}: sem fraqueza anotada (o jogo não mostra): não entro; preciso que o dono diga o elemento")
        if not fila:
            b.log(f"bosses: nenhum liberado agora; olho de novo em {agendar(lista, [], False)}")
            return
        b.log(f"bosses liberados: {', '.join(fila)}")
    despachar_loot(b)
    zerar_estrelas_pendentes(b)
    b.tentar("ler estrelas liberadas", ler_estrelas_liberadas, b)
    b.tentar("ler o acesso dos bosses", ler_requisitos, b)
    b.tentar("figuras dos bosses", lutas.figuras_bosses, b.abas["EK"], list(dict.fromkeys(list(fila or quais or []) + BOSSES)))
    morreu = False
    b.aceitar_tudo()
    for boss in quais or fila:
        if b.parar.is_set():
            break
        if not quais and (boss in b.cfg.get("bosses_pular", []) or boss in escolha_do_dono().get("pular", [])):
            b.log(f"{boss}: pulei (alguém morreu nele, esperando sua decisão)")
            continue
        if not soltar_presos(b):
            b.log("PARADO nos bosses: alguém continua dentro de uma luta")
            break
        for c, e in b.estados().items():
            if not bless_completas(e["bless"]):
                b.tentar(f"blessings do {c}", b.comprar_bless, c)
        sem_bless = [c for c, e in b.estados().items() if not bless_completas(e["bless"])]
        if sem_bless:
            b.log(f"PARADO nos bosses: sem as 7 bless: {', '.join(sem_bless)}")
            break
        b.log(f"{boss}: blessings completas em todos")      # fica escrito que foi conferido antes de entrar
        try:
            if BONUS_AUTOMATICO:
                b.tentar("bônus do Bosstiary", ativar_bonus, b)
            if not disponivel(b, boss):
                continue
            b.boss_atual = boss
            preparar_boss(b, boss)
            imbuements_do_boss(b, boss)
            com_estrela = []
            quero = lutas.estrelas_de(boss, CHARS)
            if quero:
                anotar_ligadas(boss, list(quero))       # anota antes: se o bot cair, a próxima rodada desliga
                com_estrela = b.tentar("estrelas do Bosstiary", estrelas, b, boss, quero) or []
            if not abrir_sala(b, boss):
                continue
            testando = em_teste(boss)
            b.tentar("ouvir o registro de combate", ouvir_golpes, b, boss)     # sempre: a luta se adapta pelo que lê
            inicio = time.time()
            minima = {}
            # Registro de entrada (dono, 21/12): o que cada um tem na Mochila antes da luta; o que sobrar a mais depois é drop
            b.mochila_antes = {c: raros.mochila(b.abas[c]) for c in CHARS}
            b.log(f"{boss}: entrando; Mochila anotada para comparar os drops depois da luta")
            resultado = lutar(b, boss, minima)
            devolver_vestidos(b)
            pl = plano(boss)
            if testando:
                b.tentar("medir os elementos", colher_golpes, b, boss)
            else:
                b.tentar("fechar o registro de combate", encerrar_escuta, b, boss)
            registro.registrar("boss", boss=boss, resultado={"fim": "vitória"}.get(resultado, resultado),
                               minutos=round((time.time() - inicio) / 60, 1), vida_minima=minima, armas=pl["armas"],
                               conjuntos=conjuntos_da_fase(b, boss, True), niveis=niveis(b))
            if resultado in ("fim", "incerto"):
                fases = (conjuntos_da_fase(b, boss, False), conjuntos_da_fase(b, boss, True))
                ganhou = recolher(b, boss)
                if resultado == "fim" and ganhou:          # só guarda como vencedor com a tela de fim vista
                    if not testando:
                        cofre.venceu(boss, {c: [fases[0][c], fases[1][c]] for c in CHARS})
                    if getattr(b, "saques", None):
                        b.tentar("contar a luta", lutas.registrar_luta, boss, b.saques, com_estrela)
                else:
                    b.log(f"AVISO: {boss}: não confirmei a vitória, não guardei a receita")
                soltar_presos(b)
                zerar_estrelas_pendentes(b)
                despachar_loot(b)
                continue
            morreu = resultado == "morte"
            b.formar_party()
            if morreu:                  # uma morte encerra os bosses: melhor perder boss que XP
                b.log(f"alguém morreu no {boss}")
                for c, e in b.estados().items():          # guarda a ficha da morte e repõe a bless já
                    if not bless_completas(e["bless"]):
                        b.tentar(f"ficha da morte do {c}", morte.guardar, b.abas[c], c)     # 22/12: não ficava salva
                        b.tentar(f"blessings do {c}", b.comprar_bless, c)
                if registrar_morte(boss) >= MAX_MORTES_NO_DIA:
                    b.log(f"bosses interrompidos: {MAX_MORTES_NO_DIA} mortes hoje, volto amanhã")
                    break
                b.log(f"{boss} fica para amanhã; sigo com os outros bosses")
                morreu = False
                continue
        except (Exception, SystemExit) as erro:
            b.log(f"AVISO: {boss}: {erro}")
            with open(AQUI / "erros.log", "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%d/%m %H:%M:%S')} {boss}\n{traceback.format_exc()}\n")
            b.tentar("reconectar", b.conectar)
            if any(v.get("luta") or v.get("morto") for v in (b.abas[c].js(VIDA) or {} for c in CHARS)):
                resultado = lutar(b, boss)          # nunca deixa uma luta sem vigia
                if resultado == "morte":
                    b.log(f"alguém morreu no {boss}")
                    for c, e in b.estados().items():
                        if not bless_completas(e["bless"]):
                            b.tentar(f"blessings do {c}", b.comprar_bless, c)
                    if registrar_morte(boss) >= MAX_MORTES_NO_DIA:
                        morreu = True
                        b.log(f"bosses interrompidos: {MAX_MORTES_NO_DIA} mortes hoje, volto amanhã")
                        break
                    b.log(f"{boss} fica para amanhã; sigo com os outros bosses")
                    continue
                if resultado in ("fim", "incerto"):
                    recolher(b, boss)
    b.boss_atual = None
    zerar_estrelas_pendentes(b)
    restaurar_protecao(b)
    voltar_ao_perfil(b)
    b.tentar("preços do loot", lutas.cotar_loot, b.abas.get("MS") or next(iter(b.abas.values())))
    b.tentar("figuras dos itens", figuras_jogo.gerar, figuras_jogo.nomes_conhecidos())
    quando = ""
    if not quais:
        lista = ler_lista(b)
        quando = f"; olho de novo em {agendar(lista, liberados(b, lista), morreu)}"
    b.log(f"bosses: fim da rodada{quando}")


def voltar_ao_perfil(b):
    """Depois dos bosses: arma e conjunto do perfil da caçada atual (perfis.json)."""
    p = perfil.da_caca(b.cfg["hunt"]["local"])
    if not p:
        b.log(f"AVISO: não há perfil para {b.cfg['hunt']['local']}: deixei armas e conjuntos como estão")
        return
    for c in CHARS:
        fechar_janelas(b.abas[c])
        if c in p["armas"]:
            b.tentar(f"arma do {c}", equipar, b, c, p["armas"][c])
        b.tentar(f"conjunto do {c}", k.usar, b.abas[c], p["conjuntos"][c])


def preparar_todos(b):
    """Deixa Run (caminho) e Boss (luta) preenchidos no Bosstiary de todos os bosses, sem entrar em nenhum."""
    if any(b.abas[c].js(VIDA)["luta"] for c in CHARS):
        b.log("há luta em andamento: não mexo nos conjuntos agora")
        return
    for boss in BOSSES:
        pl = plano(boss)
        for c in CHARS:
            p = b.abas[c]
            fechar_janelas(p)
            luta = garantir_conjunto(b, c, pl["barras"][c]) if c in pl["barras"] else "Bosses"
            caminho = rota(b, c, boss, pl["caminho"][c]) if pl["caminho"][c] != "Bosses" else luta
            bosstiary(b, c, boss, caminho, luta)
        b.log(f"{boss}: caminho e boss pré-selecionados")
    voltar_ao_perfil(b)


def esta_na_hora():
    """A rotação liberou de novo? Os bosses vêm antes da caçada e do treino."""
    try:
        proxima = json.loads(ESTADO.read_text(encoding="utf-8"))["proxima"]
    except (OSError, ValueError, KeyError):
        return True
    return time.time() >= proxima


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--preparar" in sys.argv:
        bot = hunt.Hunt(lambda t: print(t, flush=True))
        bot.conectar()
        preparar_todos(bot)
        sys.exit()
    if "--plano" in sys.argv:
        for boss in args or BOSSES:
            pl = plano(boss)
            print(boss, "|", " | ".join(f"{c}: {', '.join(v)}" for c, v in pl["barras"].items()))
            print("    caminho", pl["caminho"], "armas", pl["armas"])
    else:
        bot = hunt.Hunt(lambda t: print(t, flush=True))
        bot.conectar()
        rodar(bot, args or None)
