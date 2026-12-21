"""Modo Bestiário: o bot caça vários mapas, um depois do outro, até os monstros de cada mapa chegarem no nível
de Bestiary que o dono escolheu. Quando uma fase fica pronta, ele a desbloqueia (paga o gold) para a contagem seguir.

Plano (gravado pelo Hub em conhecimento/bestiario_plano.json):
    {"ativo": true, "gold_max": 5000000, "cacadas": [{"local": "Rotworm Cave", "nivel": 3}, ...]}
Estado (para a janela mostrar o progresso): conhecimento/bestiario_estado.json

Regras:
  - Nível N = N fases concluídas e DESBLOQUEADAS. A fase 1 é de graça; a partir da 2 o jogo cobra gold ("Desbloquear").
  - A caçada só termina quando TODOS os monstros dela (que existem no Bestiary) chegaram no nível nos QUATRO personagens.
  - Só desbloqueia fases até o nível pedido (não gasta gold além da meta) e nunca acima de `gold_max` por desbloqueio.
  - O local é trocado no config.json (hunt.local); o local de antes é guardado e volta quando o modo termina ou é desligado.
  - Só lê a janela Cyclopedia e clica em "Desbloquear". Não mexe em equipamento nem em conjunto.

Uso na linha de comando (sem mexer no jogo, a não ser o 'ler'):
  python bestiario_modo.py ver              plano e estado
  python bestiario_modo.py ler "Rotworm Cave" 3     lê (e desbloqueia o que está pronto) nos quatro; precisa do jogo aberto
"""
from __future__ import annotations

from explorar import TIME
import json
import re
import sys
import time
from pathlib import Path

AQUI = Path(__file__).parent
PLANO = AQUI / "conhecimento" / "bestiario_plano.json"
ESTADO = AQUI / "conhecimento" / "bestiario_estado.json"
CHARS = ("EK", "RP", "ED", "MS")
GOLD_MAX_PADRAO = 5_000_000
NIVEL_MAXIMO = 99          # entrada sem fase seguinte: nada mais a desbloquear

JANELA = ".cyclopedia-window"
CAMPO_BUSCA = f"{JANELA} .cyc-cat-search, {JANELA} .cyc-search"

LER_FASE = r"""(() => { const w = document.querySelector('.cyclopedia-window'); if (!w) return null;
  const nome = w.querySelector('h2')?.childNodes[0]?.textContent.trim() || '';
  const carta = w.querySelector('.cyc-stage-card.next, .cyc-stage-card.current');
  const n = carta ? +((carta.querySelector('.cyc-stage-head strong')?.textContent.match(/\d+/) || [0])[0]) : 0;
  const custo = w.querySelector('.cyc-stage-cost')?.getAttribute('title') || '';
  return {nome, n, pronta: !!w.querySelector('.cyc-stage-card.next'), botao: !!w.querySelector('button.cyc-unlock'),
          custo, texto: w.innerText}; })()"""
DESBLOQUEAR = r"""(() => { const b = document.querySelector('.cyclopedia-window button.cyc-unlock'); if (!b || b.disabled) return false; b.click(); return true; })()"""
PAGINA_SEGUINTE = r"""(() => { const b = document.querySelector('.cyclopedia-window button.cyc-page-next'); if (!b || b.disabled) return false; b.click(); return true; })()"""


# ---------- arquivos ----------
def _ler(arquivo: Path, vazio):
    try:
        return json.loads(arquivo.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return vazio


def _gravar(arquivo: Path, dados) -> None:
    arquivo.parent.mkdir(exist_ok=True)
    tmp = arquivo.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(arquivo)


def ler_plano() -> dict:
    """O plano do dono, já limpo: só caçadas com local e nível >= 1."""
    plano = _ler(PLANO, {})
    plano["cacadas"] = [{"local": c["local"], "nivel": max(1, int(c.get("nivel", 1)))}
                        for c in plano.get("cacadas", []) if c.get("local")]
    return plano


def ativo() -> bool:
    plano = ler_plano()
    return bool(plano.get("ativo") and plano["cacadas"])


def versao_do_plano() -> float:
    try:
        return PLANO.stat().st_mtime
    except OSError:
        return 0.0


def ler_estado() -> dict:
    return _ler(ESTADO, {})


def chave(local: str, nivel: int) -> str:
    return f"{local}|{nivel}"


def monstros_da_cacada(local: str) -> list[str]:
    import perfil
    return list(perfil.do_catalogo(local))


# ---------- config.json ----------
def local_do_config() -> str:
    return _ler(AQUI / "config.json", {}).get("hunt", {}).get("local", "")


def definir_local(local: str) -> bool:
    """Troca hunt.local no config.json (mesma edição cirúrgica do perfil.aplicar: o resto do arquivo não muda)."""
    cfg = AQUI / "config.json"
    texto = cfg.read_text(encoding="utf-8")
    novo, n = re.subn(r'("hunt"\s*:\s*\{[^{}]*?"local"\s*:\s*)"(?:[^"\\]|\\.)*"',
                      lambda m: m[1] + json.dumps(local, ensure_ascii=False), texto, count=1)
    if n != 1 or json.loads(novo)["hunt"]["local"] != local:
        return False
    cfg.write_text(novo, encoding="utf-8")
    return True


# ---------- leitura do Bestiary ----------
def _esperar(p, expressao, segundos=4.0):
    return p.esperar(expressao, timeout=segundos, intervalo=0.15)


def abrir(p) -> bool:
    from retirar import fechar_janelas
    fechar_janelas(p)
    p.js("document.querySelector('#nav-cyclopedia')?.click()")
    if not _esperar(p, f"!!document.querySelector('{JANELA}')"):
        return False
    p.js(f"[...document.querySelectorAll('{JANELA} button')].find(e => /^bestiary$/i.test(e.innerText.trim()))?.click()")
    return bool(_esperar(p, f"!!document.querySelector('{CAMPO_BUSCA}')", 5.0))


def _numero(texto: str) -> int:
    return int(re.sub(r"\D", "", texto or "") or 0)


def _abates(texto: str) -> int:
    linhas = [l.strip() for l in texto.split("\n") if l.strip()]
    if "TOTAL DE ABATES" in linhas:
        for l in linhas[linhas.index("TOTAL DE ABATES") + 1:linhas.index("TOTAL DE ABATES") + 4]:
            if re.fullmatch(r"[\d.]+", l):
                return _numero(l)
    return 0


def ler_monstro(p, nome: str) -> dict | None:
    """Abre a ficha do monstro no Bestiary e devolve {nivel, n, pronta, custo, abates}; None se não achou."""
    n = json.dumps(nome)
    p.js(f"document.querySelector('{JANELA} .cyc-back')?.click()")
    if not _esperar(p, f"!!document.querySelector('{CAMPO_BUSCA}')"):
        if not abrir(p):
            return None
    p.js("(() => { const i = document.querySelector(%s); i.value = %s; i.dispatchEvent(new Event('input', {bubbles: true})); })()"
         % (json.dumps(CAMPO_BUSCA), n))
    cartao = ("(() => { const e = [...document.querySelectorAll('%s button.cyc-entry-card')]"
              ".find(e => e.querySelector('.cyc-entry-name')?.textContent.trim() === %s); if (!e) return false; e.click(); return true; })()" % (JANELA, n))
    achou = False
    for _ in range(8):                                   # o nome pode cair numa página que não é a primeira
        if _esperar(p, cartao, 2.0):
            achou = True
            break
        if not p.js(PAGINA_SEGUINTE):
            break
        time.sleep(0.4)
    if not achou:
        return None
    if not _esperar(p, f"document.querySelector('{JANELA} h2')?.childNodes[0]?.textContent.trim() === {n}"):
        return None
    _esperar(p, f"!!document.querySelector('{JANELA} .cyc-stage-card')", 3.0)
    f = p.js(LER_FASE)
    if not f or f["nome"] != nome:
        return None
    nivel = f["n"] - 1 if f["n"] else NIVEL_MAXIMO      # a carta atual/pronta é a Fase N: N-1 fases já valem
    return {"nivel": nivel, "n": f["n"], "pronta": f["pronta"] and f["botao"], "custo": _numero(f["custo"]),
            "abates": _abates(f["texto"])}


def _ler_char(p, c, monstros, nivel, gold_max, desbloquear, log):
    """Lê todos os monstros num personagem e desbloqueia as fases prontas até o nível pedido."""
    from retirar import fechar_janelas
    saida = {}
    try:
        if not abrir(p):
            return {"_erro": "não abriu o Bestiary"}
        for nome in monstros:
            r = ler_monstro(p, nome)
            if r is None:
                r = ler_monstro(p, nome)                  # uma segunda tentativa: aba escondida demora
            for _ in range(8):                            # fase pronta depois de outra pronta: desbloqueia em sequência
                if not (r and r["pronta"] and r["n"] <= nivel and desbloquear):
                    break
                if r["custo"] > gold_max:
                    r["bloqueio"] = f"custa {r['custo']:,} gold (limite {gold_max:,})".replace(",", ".")
                    break
                p.js(DESBLOQUEAR)
                depois = None
                for _ in range(10):
                    time.sleep(0.4)
                    depois = ler_monstro(p, nome)
                    if depois and depois["n"] != r["n"]:
                        break
                if depois and depois["n"] > r["n"]:
                    log(f"{c}: {nome}: fase {r['n']} desbloqueada ({r['custo']:,} gold)".replace(",", "."))
                    r = depois
                else:
                    r["bloqueio"] = "o jogo não desbloqueou (falta gold?)"
                    break
            saida[nome] = r
    finally:
        fechar_janelas(p)
    return saida


def conferir(abas, local: str, nivel: int, gold_max: int = GOLD_MAX_PADRAO, log=print, desbloquear: bool = True) -> dict:
    """Lê o Bestiary dos quatro e desbloqueia o que está pronto. completa = todos os monstros no nível em todos os chars."""
    from cdp import juntos
    monstros = monstros_da_cacada(local)
    if not monstros:
        return {"local": local, "nivel": nivel, "completa": False, "erro": "não sei os monstros desta caçada", "chars": {}}
    chars = [c for c in CHARS if c in abas]
    lido = juntos(chars, lambda c: _ler_char(abas[c], c, monstros, nivel, gold_max, desbloquear, log))
    ausentes = sorted({m for c in chars for m, r in lido[c].items() if r is None})
    lidos_ok = [m for m in monstros if m not in ausentes]
    erros = [f"{c}: {d['_erro']}" for c, d in lido.items() if "_erro" in d]
    faltam = []
    for c in chars:
        for m in lidos_ok:
            r = lido[c].get(m)
            if r is None or r["nivel"] < nivel:
                faltam.append((c, m))
    sem_aba = [c for c in TIME if c not in abas]       # personagem sem aba: não dá para saber, então não conta como pronto
    erros += [f"{c}: sem aba aberta" for c in sem_aba]
    # só avança quando TODOS os monstros estão no nível pedido em TODOS os personagens; monstro que não consegui ler também segura
    completa = bool(lidos_ok) and not erros and not faltam and not ausentes
    return {"local": local, "nivel": nivel, "hora": time.time(), "completa": completa, "monstros": monstros,
            "ausentes": ausentes, "erros": erros, "chars": lido,
            "faltam": [f"{c}: {m}" for c, m in faltam],
            "bloqueios": [f"{c}: {m}: {r['bloqueio']}" for c in chars for m, r in lido[c].items() if r and r.get("bloqueio")]}


# ---------- o plano, passo a passo ----------
def _resumo(res: dict) -> dict:
    """O que a janela do Hub precisa: por monstro, o menor nível entre os quatro."""
    por_monstro = {}
    for m in res.get("monstros", []):
        niveis = [d[m]["nivel"] for d in res["chars"].values() if d.get(m)]
        abates = [d[m]["abates"] for d in res["chars"].values() if d.get(m)]
        por_monstro[m] = {"nivel": min(niveis) if niveis else None, "abates": min(abates) if abates else None}
    return {"nivel_alvo": res["nivel"], "completa": res["completa"], "hora": res.get("hora"), "monstros": por_monstro,
            "ausentes": res.get("ausentes", []), "bloqueios": res.get("bloqueios", []), "erros": res.get("erros", [])}


def escolher(bot) -> str | None:
    """Devolve a caçada que o bot deve fazer agora, ou None se o modo está desligado ou terminou.

    Lê só a primeira caçada que ainda não está completa (as completas ficam guardadas: nível de Bestiary não cai)."""
    plano = ler_plano()
    estado = ler_estado()
    if not (plano.get("ativo") and plano["cacadas"]):
        return None
    estado.setdefault("concluidas", {})
    estado.setdefault("cacadas", {})
    if plano.get("voltar_para"):                            # o dono disse para onde voltar: vale mais que o local de agora
        estado["original"] = plano["voltar_para"]
    elif not estado.get("original"):
        estado["original"] = local_do_config()              # volta para este local quando acabar
    gold_max = int(plano.get("gold_max") or GOLD_MAX_PADRAO)
    alvo = None
    for item in plano["cacadas"]:
        k = chave(item["local"], item["nivel"])
        if k in estado["concluidas"]:
            continue
        res = conferir(bot.abas, item["local"], item["nivel"], gold_max, bot.log)
        if not ativo():                                     # desligado durante a leitura
            return None
        estado["cacadas"][item["local"]] = _resumo(res)
        estado["atual"] = item["local"]
        if res["completa"]:
            estado["concluidas"][k] = time.time()
            bot.log(f"bestiário: {item['local']} chegou no nível {item['nivel']} nos quatro")
            continue
        if res.get("erro") or res.get("erros"):
            bot.log(f"AVISO: bestiário: {item['local']}: {res.get('erro') or '; '.join(res['erros'])}")
        for b in res.get("bloqueios", []):
            bot.log(f"AVISO: bestiário: {b}")
        if res.get("ausentes"):
            bot.log(f"bestiário: não achei no Bestiary: {', '.join(res['ausentes'])} (não contam para a meta)")
        alvo = item["local"]
        faltam = res.get("faltam", [])
        bot.log(f"bestiário: {alvo}, meta nível {item['nivel']}: faltam {len(faltam)} (char: monstro)"
                + (f" ex.: {faltam[0]}" if faltam else ""))
        break
    if alvo is None:
        estado["atual"] = None
        bot.log("bestiário: todas as caçadas do plano chegaram na meta. Modo desligado.")
        plano["ativo"] = False
        _gravar(PLANO, plano)
    _gravar(ESTADO, estado)
    return alvo


def restaurar() -> str | None:
    """Modo desligado ou terminado: o local de antes volta. Devolve o local restaurado, ou None se não havia o que fazer."""
    estado = ler_estado()
    original = estado.get("original")
    if not original:
        return None
    atual = estado.get("atual")
    estado["original"] = None
    estado["atual"] = None
    _gravar(ESTADO, estado)
    if atual and local_do_config() != atual:                # o dono já trocou a caçada à mão: fica a dele
        return None
    if original != local_do_config() and definir_local(original):
        return original
    return None


def main(args):
    sys.stdout.reconfigure(encoding="utf-8")
    comando = args[0] if args else "ver"
    if comando == "ver":
        print(json.dumps({"plano": ler_plano(), "estado": ler_estado()}, ensure_ascii=False, indent=1))
    elif comando == "ler" and len(args) >= 3:
        from explorar import contas
        abas = contas()
        res = conferir(abas, args[1], int(args[2]), log=print, desbloquear="--desbloquear" in args)
        print(json.dumps(_resumo(res), ensure_ascii=False, indent=1))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
