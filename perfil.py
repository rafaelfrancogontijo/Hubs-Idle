"""Um perfil por caçada (arma e conjunto de cada um), guardado em perfis.json. Os imbuements ficam no config.json.

  python perfil.py ver                                  perfis salvos
  python perfil.py propor "Nome da caçada" [monstros]   monta uma proposta; não muda nada no jogo nem no bot
  python perfil.py salvar "Nome da caçada"              salva a proposta (o dono conferiu)
  python perfil.py comparar                             XP, gold e saldo por hora de cada caçada

Trocar o local da caçada continua sendo decisão do dono (config.json, hunt.local).
"""
import json
import re
import sys
import time
from pathlib import Path

AQUI = Path(__file__).parent
PERFIS = AQUI / "perfis.json"
PROPOSTA = AQUI / "conhecimento" / "proposta_perfil.json"
CATALOGO = AQUI / "conhecimento" / "catalogo.json"
FICHAS = AQUI / "conhecimento" / "monstros.json"
DESCRICOES = AQUI / "conhecimento" / "descricoes.json"
TROCAR = AQUI / "conhecimento" / "trocar.flag"
import explorar
from explorar import DA_PARTY as CHARS              # só quem esta party tem
ELEMENTOS = ("Físico", "Fogo", "Terra", "Energia", "Gelo", "Sagrado", "Morte", "Life Drain")


def ler(arquivo, vazio):
    try:
        return json.loads(arquivo.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return vazio


def gravar(arquivo, dados):
    arquivo.parent.mkdir(exist_ok=True)
    arquivo.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")


def da_caca(local):
    """{"armas": {...}, "conjuntos": {...}} da caçada, ou None: sem perfil o bot não entra."""
    p = ler(PERFIS, {}).get(local)
    if not p or any(not p.get("conjuntos", {}).get(c) for c in CHARS):
        return None
    atual, _ = propor(local, [])        # dono, 22/12: arma e magias saem sempre do banco de resistências
    return {"armas": atual["armas"], "conjuntos": atual["conjuntos"]} if atual else p


def janela_de_cacadas():
    """Abre a lista de caçadas no EK. Só para ler: quem chama fecha com fechar_janelas."""
    from explorar import contas
    from retirar import fechar_janelas
    abas = contas(False)
    ek = abas.get("EK") or next(iter(abas.values()))      # sem EK, qualquer conta logada lê a lista
    if ek.js("!!document.querySelector('.boss-hud')"):
        raise RuntimeError("há um boss na tela: tente depois da luta")
    fechar_janelas(ek)
    ek.js("document.querySelector('#nav-start-hunt').click()")
    time.sleep(2)
    ek.js("[...document.querySelectorAll('button')].find(e => e.innerText.trim() === 'Caçadas' && e.getBoundingClientRect().width)?.click()")
    time.sleep(2)
    return ek


def catalogo(atualizar=False):
    """{caçada: {monstros, ordem, figura, recorde}} dos cartões do jogo. Não escolhe nem inicia nada."""
    guardado = ler(CATALOGO, {})
    if guardado and not atualizar and isinstance(next(iter(guardado.values())), dict):
        return guardado
    from retirar import fechar_janelas
    ek = janela_de_cacadas()
    # o jogo só desenha a figura do cartão que está na tela: rola um por um e espera o desenho
    ek.js(r"""(async () => { if (document.visibilityState !== 'visible') return;   // tela escondida não desenha e o relógio anda a 1 por segundo
      const pausa = ms => new Promise(r => setTimeout(r, ms));
      const pintado = c => { const d = c.getContext('2d')?.getImageData(0, 0, c.width, c.height).data; for (let i = 3; d && i < d.length; i += 4) if (d[i]) return true; return false; };
      for (const e of document.querySelectorAll('button.hunt-catalog-card')) { const c = e.querySelector('canvas'); if (!c || pintado(c)) continue;
        e.scrollIntoView({block: 'center'}); for (let i = 0; i < 20 && !pintado(c); i++) await pausa(50); } })()""")
    cartoes = ek.js(r"""[...document.querySelectorAll('button.hunt-catalog-card')].map(e => ({
      nome: e.querySelector('.hunt-entry-copy strong')?.textContent.trim(), ordem: +(e.querySelector('.hunt-card-ordinal')?.textContent.match(/\d+/) || [0])[0],
      monstros: e.querySelector('.hunt-entry-monster')?.textContent.split(',').map(s => s.trim()).filter(Boolean),
      figura: e.querySelector('canvas')?.toDataURL().split(',')[1] || '',
      recorde: [...e.querySelectorAll('.hunt-catalog-card-best')].map(b => [...b.children].map(x => x.textContent.trim()).join(' ')).join('  |  ')}))""") or []
    fechar_janelas(ek)
    lido = {c["nome"]: {k: c[k] for k in ("monstros", "ordem", "figura", "recorde")} for c in cartoes if c.get("nome") and c.get("monstros")}
    if not lido:
        return guardado
    # a janela do jogo às vezes vem filtrada (já gravou só 10 das 111): o que já era conhecido não some
    for nome, velho in guardado.items():
        if nome not in lido:
            lido[nome] = velho
        elif sem_figura(lido[nome]["figura"]):
            lido[nome]["figura"] = velho.get("figura", "")
    gravar(CATALOGO, lido)
    return lido


def sem_figura(figura):
    """Cartão que o jogo ainda não desenhou vira um PNG transparente, bem pequeno."""
    return len(figura or "") < 800


def catalogo_velho():
    """Vale ler o jogo de novo: nunca li, li só um pedaço, ou faz mais de um dia (recordes mudam)."""
    return len(ler(CATALOGO, {})) < 50 or time.time() - CATALOGO.stat().st_mtime > 86400


def dados_da_lista(jogo, fichas):
    """Figura de quem não tem (a do 1º monstro) e as fichas já lidas, para a janela mostrar sem esperar o jogo."""
    usadas = {m: {"nome": m, **fichas[m]} for i in jogo.values() for m in i["monstros"] if m in fichas}
    for nome, info in jogo.items():
        primeira = next((usadas[m] for m in info["monstros"] if m in usadas), None)
        if sem_figura(info.get("figura")) and primeira:
            jogo[nome] = {**info, "figura": primeira.get("figura", "")}
    return jogo, usadas


def do_catalogo(local):
    return next((i["monstros"] for nome, i in catalogo().items() if nome.lower() == local.lower()), [])


def ficha_do_texto(texto):
    """Vida, XP, golpe e resistências, do texto da ficha do Bestiary."""
    linhas = [l.strip() for l in texto.split("\n") if l.strip()]
    depois = lambda rotulo: linhas[linhas.index(rotulo) + 1] if rotulo in linhas[:-1] else ""
    numero = lambda s: int(re.sub(r"\D", "", s) or 0)
    res = {e: numero(depois(e)) for e in ELEMENTOS if depois(e).endswith("%")}
    return {"vida": numero(depois("Pontos de vida")), "xp": numero(depois("Experiência")), "golpe": depois("Corpo a corpo"), "res": res}


def detalhar(local):
    """Lê no jogo a descrição da caçada e a ficha de cada monstro que ainda não está guardada."""
    info = catalogo().get(local)
    if not info:
        return "", {}
    fichas, descricoes = ler(FICHAS, {}), ler(DESCRICOES, {})
    faltam = [m for m in info["monstros"] if m not in fichas]
    if faltam or local not in descricoes:
        from retirar import fechar_janelas
        ek = janela_de_cacadas()
        ek.js("[...document.querySelectorAll('button.hunt-catalog-card')].find(e => e.querySelector('strong')?.textContent.trim() === %s)?.click()" % json.dumps(local))
        time.sleep(2.5)
        ek.js("[...document.querySelectorAll('button.hunt-tier')].pop()?.click()")       # no maior pull todos aparecem
        time.sleep(1)
        texto = ek.js("document.querySelector('.hunt-window')?.innerText") or ""
        linhas = [l.strip() for l in texto.split("\n") if l.strip()]
        if "Adicionar ao roteiro" in linhas[:-1]:
            trecho = linhas[linhas.index("Adicionar ao roteiro") + 1]
            descricoes[local] = "" if trecho in ("Seu recorde", "Tamanho do pull") else trecho
            gravar(DESCRICOES, descricoes)
        for nome in faltam:
            botao = "[...document.querySelectorAll('button.hunt-monster')].find(e => e.querySelector('.hunt-monster-name')?.textContent.trim() === %s)" % json.dumps(nome)
            figura = ek.js("%s?.querySelector('canvas')?.toDataURL().split(',')[1] || ''" % botao)
            ek.js("%s?.click()" % botao)
            time.sleep(2)
            ficha = ek.js("document.querySelector('.cyclopedia-window')?.innerText") or ""
            if nome in [l.strip() for l in ficha.split("\n")]:                          # só guarda se a ficha é dele
                lida = ficha_do_texto(ficha)
                if lida["vida"] and lida["res"]:
                    fichas[nome] = {**lida, "figura": figura}
                    gravar(FICHAS, fichas)
            ek.js("[...document.querySelectorAll('.cyclopedia-window button')].find(b => b.innerText.trim() === '×')?.click()")
            time.sleep(1)
        fechar_janelas(ek)
        anotar_resistencias(info["monstros"], fichas)
    return descricoes.get(local, ""), {m: fichas[m] for m in info["monstros"] if m in fichas}


def anotar_resistencias(monstros, fichas):
    """O banco do bot só cresce: monstro que ele não conhecia entra com as resistências da ficha."""
    banco = json.loads((AQUI / "bosses.json").read_text(encoding="utf-8"))
    novos = {m: fichas[m]["res"] for m in monstros if m in fichas and m not in banco["monstros"]}
    if novos:
        banco["monstros"].update(novos)
        gravar(AQUI / "bosses.json", banco)


def conjuntos_que_faltam(conjuntos):
    """Confere na tela se os conjuntos propostos existem no jogo (só lê a lista de cada char)."""
    import conjunto as k
    from explorar import contas
    abas = contas(False)
    return [f"{c}: '{nome}'" for c, nome in conjuntos.items() if nome not in k.opcoes(abas[c])]


DANO = {"EK": ("Físico",), "RP": ("Físico", "Sagrado"), "ED": ("Gelo", "Terra"), "MS": ("Fogo", "Energia")}
TETO_MORTOS_H = 2200          # nos recordes do jogo, mesmo em mapa fraco, o grupo para por volta disso
ESTIMATIVAS_ARQ = AQUI / "conhecimento" / "estimativas.json"


def _nivel_atual(medidas):
    com_nv = [t["nivel_medio"] for t in medidas if t.get("nivel_medio")]
    return com_nv[-1] if com_nv else None


def estimativas_completas(salvar_banco=False):
    """XP/h e saldo/h estimados por caçada, ponderados por nível e calibrados pelas medições reais."""
    fichas, cat = ler(FICHAS, {}), catalogo()
    arq_med = AQUI / "conhecimento" / "medicoes.jsonl"
    if not arq_med.exists():
        return {}
    medidas = [json.loads(l) for l in arq_med.read_text(encoding="utf-8").splitlines() if l.strip()]
    completa = lambda n: n in cat and all(m in fichas for m in cat[n]["monstros"])
    medidas = [t for t in medidas if t.get("min", 0) >= 8 and t.get("mortos_h") and t.get("xp_bruta_h") and completa(t["local"])]
    if not medidas:
        return {}
    nv_atual = _nivel_atual(medidas)
    pesos = {c: sum(t.get("dps", {}).get(c, 0) for t in medidas) or 1 for c in CHARS}
    media = lambda n, k: sum(fichas[m].get(k, 0) for m in cat[n]["monstros"]) / len(cat[n]["monstros"])

    def fator(n):              # quanto do nosso dano os monstros recebem, cada char no melhor elemento dele
        res = [fichas[m]["res"] for m in cat[n]["monstros"]]
        return sum(pesos[c] * sum(max(r.get(e, 100) for e in DANO[c]) for r in res) / len(res) for c in CHARS) / sum(pesos.values()) / 100

    def peso_medida(t):
        nv = t.get("nivel_medio")
        if nv_atual and nv:
            return 1.0 / (1.0 + 0.05 * abs(nv_atual - nv))
        return 1.0

    def escala_nivel(t):
        nv = t.get("nivel_medio")
        if nv_atual and nv and nv_atual > nv:
            return min(1.35, 1.0 + 0.004 * (nv_atual - nv))
        return 1.0

    w_sum = sum(peso_medida(t) for t in medidas)
    dano = sum(peso_medida(t) * escala_nivel(t) * t["mortos_h"] * media(t["local"], "vida") / fator(t["local"]) for t in medidas) / w_sum
    parte = sum(peso_medida(t) * t["xp_bruta_h"] / (t["mortos_h"] * media(t["local"], "xp")) for t in medidas) / w_sum
    com_saldo = [t for t in medidas if "saldo_h" in t]
    saldo_por_morto = (sum(peso_medida(t) * (t["saldo_h"] / t["mortos_h"]) for t in com_saldo) / sum(peso_medida(t) for t in com_saldo)) if com_saldo else 0
    limite = 1.2 * max(media(t["local"], "vida") for t in medidas)      # acima disso ninguém sobreviveu para medir

    reais_por_local = {}
    for t in medidas:
        reais_por_local.setdefault(t["local"], []).append(t)

    antigas = ler(ESTIMATIVAS_ARQ, {})
    saida = {}
    for n in cat:
        if not completa(n):
            continue
        mortos_est = min(TETO_MORTOS_H, dano * fator(n) / media(n, "vida"))
        xp_est = mortos_est * media(n, "xp") * parte
        gold_npc = media(n, "gold_npc")
        saldo_est = (mortos_est * gold_npc) if gold_npc else (mortos_est * saldo_por_morto)
        coer = None
        if n in reais_por_local and n in antigas and antigas[n].get("xp"):
            real_xp = sum(t["xp_bruta_h"] for t in reais_por_local[n]) / len(reais_por_local[n])
            desvio = (real_xp - antigas[n]["xp"]) / antigas[n]["xp"]
            coer = {"desvio_xp_pct": round(desvio * 100, 1), "coerente": abs(desvio) <= 0.25}
        saida[n] = {"xp": xp_est, "saldo": saldo_est, "risco": media(n, "vida") > limite, "coerencia": coer}

    if salvar_banco:
        for n, d in saida.items():
            antigas[n] = {"xp": round(d["xp"]), "saldo": round(d["saldo"]), "nivel_medio": nv_atual}
        gravar(ESTIMATIVAS_ARQ, antigas)
    return saida


def estimativas():
    """XP/h aproximado de cada caçada (por personagem, sem bônus, como o recorde do jogo), a partir das medições do bot.
    Devolve {caçada: (xp_h, arriscada)}."""
    return {n: (d["xp"], d["risco"]) for n, d in estimativas_completas().items()}


def coerencia(local):
    """Compara a estimativa salva em conhecimento/estimativas.json com as medições reais do local."""
    est = ler(ESTIMATIVAS_ARQ, {}).get(local)
    arq_med = AQUI / "conhecimento" / "medicoes.jsonl"
    if not est or not arq_med.exists():
        return None
    reais = [json.loads(l) for l in arq_med.read_text(encoding="utf-8").splitlines() if l.strip()]
    reais = [t for t in reais if t.get("local") == local and t.get("min", 0) >= 8 and t.get("xp_bruta_h")]
    if not reais:
        return None
    xp_real = sum(t["xp_bruta_h"] for t in reais) / len(reais)
    saldo_real = sum(t.get("saldo_h", 0) for t in reais) / len(reais)
    desvio = (xp_real - est["xp"]) / est["xp"] if est.get("xp") else 0
    return {
        "local": local, "xp_estimado": est.get("xp"), "xp_real": round(xp_real),
        "saldo_estimado": est.get("saldo"), "saldo_real": round(saldo_real),
        "desvio_xp_pct": round(desvio * 100, 1), "coerente": abs(desvio) <= 0.25,
    }


def mostrar(local):
    """Tudo o que a janela do aplicativo mostra de uma caçada. Devolve (pode_aplicar, dados)."""
    descricao, fichas = detalhar(local)
    atual = ler(AQUI / "config.json", {}).get("hunt", {}).get("local", "")
    info = catalogo().get(local, {})
    dados = {"descricao": descricao, "recorde": info.get("recorde", ""),
             "monstros": [{"nome": m, **fichas[m]} for m in info.get("monstros", []) if m in fichas]}
    media = lambda fs, k: round(sum(f[k] for f in fs) / len(fs)) if fs else 0
    forca = ""
    if fichas:
        forca = f"Força (média dos monstros): {media(list(fichas.values()), 'vida')} de vida, {media(list(fichas.values()), 'xp')} de XP."
        if atual and atual != local:
            hoje = list(detalhar(atual)[1].values())
            if hoje:
                forca += f"\nNa sua caçada atual ({atual}): {media(hoje, 'vida')} de vida, {media(hoje, 'xp')} de XP."
    salvo = da_caca(local)
    p, faltam = propor(local, [])
    if not p:
        return False, {**dados, "texto": "Não dá para propor. Falta ler:\n  " + "\n  ".join(faltam)}
    if salvo:
        p.update(salvo)
    gravar(PROPOSTA, {local: p})
    linhas = ([forca, ""] if forca else []) + ["O que o bot vai usar" + (" (perfil já salvo):" if salvo else " (proposta nova):")]
    linhas += [f"  {c}: conjunto '{p['conjuntos'][c]}'" + (f", arma {p['armas'][c]}" if c in p["armas"] else "") for c in CHARS if c in p["conjuntos"]]
    avisos = []
    if fichas and atual and atual != local and detalhar(atual)[1]:
        aumento = media(list(fichas.values()), "vida") / media(list(detalhar(atual)[1].values()), "vida") - 1
        if aumento > 0.2:                      # Energy Library, 55% acima: o EK morreu em menos de um minuto
            avisos.append(f"RISCO DE MORTE: monstros {aumento:.0%} mais fortes que os da caçada atual, no nível mais difícil.")
    if p["recebem"]["Morte"] < 50:
        avisos.append("Morte quase não causa dano aqui: confira se algum conjunto usa a runa SD.")
    if not ler(AQUI / "config.json", {}).get("imbuements_por_local", {}).get(local):
        avisos.append("Não há imbuements configurados para esta caçada: o bot não vai renovar.")
    from motor import defesa as defesa_motor, imbuements as imbu_motor
    elem_prot = defesa_motor.elemento_predominante_hunt(fichas)
    linha_prot = defesa_motor.IMBUEMENT_PROTECAO.get(elem_prot) if elem_prot else None
    if elem_prot and linha_prot and linha_prot in imbu_motor.protecoes_ignoradas():
        avisos.append(
            f"Proteção de {elem_prot} ({linha_prot}) está ignorada por custo alto no leilão: avalie evitar esta caçada."
        )
    ausentes = conjuntos_que_faltam(p["conjuntos"])
    if ausentes:
        avisos.append("Conjuntos que não existem no jogo: " + ", ".join(ausentes) + ". Sem eles o bot não entra.")
    avisos.append("Não achei nível recomendado para caçada no jogo. A dificuldade é sempre a mais difícil.")
    return not ausentes, {**dados, "texto": "\n".join(linhas + ["", "Atenção:"] + [f"  - {a}" for a in avisos])}


def aplicar(local):
    """O dono escolheu no aplicativo: salva o perfil, troca o local e avisa o bot."""
    p = ler(PROPOSTA, {}).get(local)
    if not p:
        return False, "Veja a proposta antes de aplicar."
    salvar(local, p)
    cfg = AQUI / "config.json"
    texto = cfg.read_text(encoding="utf-8")
    novo, n = re.subn(r'("hunt"\s*:\s*\{[^{}]*?"local"\s*:\s*)"(?:[^"\\]|\\.)*"', lambda m: m[1] + json.dumps(local, ensure_ascii=False), texto, count=1)
    if n != 1 or json.loads(novo)["hunt"]["local"] != local:
        return False, "Não consegui trocar o local no config.json: nada mudou."
    cfg.write_text(novo, encoding="utf-8")
    TROCAR.parent.mkdir(exist_ok=True)
    TROCAR.write_text(local, encoding="utf-8")
    return True, f"Caçada trocada para {local}."


def salvar(local, p):
    gravar(PERFIS, {**ler(PERFIS, {}), local: {"armas": p["armas"], "conjuntos": p["conjuntos"]}})
    banco = json.loads((AQUI / "bosses.json").read_text(encoding="utf-8"))
    if local not in banco.setdefault("locais", {}):      # a checagem da caçada precisa dos monstros; só acrescenta
        banco["locais"][local] = p["monstros"]
        gravar(AQUI / "bosses.json", banco)


def propor(local, monstros):
    import bosses                      # importado aqui: bosses usa o hunt
    import fraquezas
    banco = json.loads((AQUI / "bosses.json").read_text(encoding="utf-8"))
    monstros = monstros or banco.get("locais", {}).get(local, []) or do_catalogo(local)
    faltam = [m for m in monstros if m not in banco["monstros"]]
    if not monstros or faltam:
        return None, faltam or ["a lista de monstros da caçada"]
    res = fraquezas.media(monstros, banco["monstros"])
    res = {e: res.get(e, 100) for e in ("Físico", "Fogo", "Terra", "Energia", "Gelo", "Sagrado", "Morte")}
    pl = bosses.plano(None, res)
    conjuntos = {**pl["caminho"], "EK": "EK hunt"}             # os conjuntos de área que já existem no jogo
    armas = pl["armas"]
    if explorar.PARTY.get("contas"):                       # outra party: os conjuntos e a arma DELA
        conjuntos, armas = da_party(local)
    return {"monstros": monstros, "recebem": res, "armas": armas, "conjuntos": conjuntos}, []


def da_party(local):
    """(conjuntos, armas) de uma party que não é a principal: o "OT <caçada>" se o Otimizar já criou, senão o que
    cada personagem está usando agora. A arma só muda se o Otimizar escolheu uma para este lugar."""
    import conjunto as k
    abas = explorar.contas(False)
    feito = ler(AQUI / "conhecimento" / "otimo.json", {}).get(local, {}).get("chars", {})
    conjuntos, armas = {}, {}
    for c in CHARS:
        if c not in abas:
            continue
        novo = ("OT " + local)[:20].strip()
        conjuntos[c] = novo if novo in k.opcoes(abas[c]) else k.em_uso(abas[c])
        if feito.get(c, {}).get("feito") and feito[c].get("arma"):
            armas[c] = feito[c]["arma"]
    return conjuntos, armas


def comparar():
    locais = {}
    for linha in (AQUI / "conhecimento" / "medicoes.jsonl").read_text(encoding="utf-8").splitlines():
        t = json.loads(linha)
        if t.get("min", 0) >= 8:                               # trecho curto engana
            locais.setdefault(t["local"], []).append(t)
    for local, ts in locais.items():
        minutos = sum(t["min"] for t in ts)
        media = lambda k: sum(t.get(k, 0) * t["min"] for t in ts) / minutos
        print(f"{local}: {minutos / 60:.1f} h medidas | XP/h {media('xp_h') / 1e6:.1f}kk | gold/h {media('gold_h') / 1e3:.0f}k"
              f" | gasto/h {media('gasto_h') / 1e3:.0f}k | saldo/h {media('saldo_h') / 1e3:.0f}k")


def main(args):
    comando, resto = (args[0] if args else "ver"), args[1:]
    if comando == "ver":
        for local, p in ler(PERFIS, {}).items():
            print(local, "| armas", p["armas"], "| conjuntos", p["conjuntos"])
    elif comando == "propor" and resto:
        p, faltam = propor(resto[0], resto[1:])
        if not p:
            print("Não dá para propor. Falta ler:", ", ".join(faltam))
            return
        gravar(PROPOSTA, {resto[0]: p})
        print(f"Proposta para {resto[0]} (nada foi aplicado):")
        print("  os monstros recebem:", ", ".join(f"{e} {v:.0f}%" for e, v in p["recebem"].items()))
        for c in CHARS:
            print(f"  {c}: conjunto '{p['conjuntos'][c]}'" + (f", arma {p['armas'][c]}" if c in p["armas"] else ""))
        print(f'Se estiver certo: python perfil.py salvar "{resto[0]}"')
    elif comando == "salvar" and resto:
        p = ler(PROPOSTA, {}).get(resto[0])
        if not p:
            print("Não há proposta para essa caçada. Rode o 'propor' antes.")
            return
        salvar(resto[0], p)
        print("Perfil salvo:", resto[0])
    elif comando == "lista":                                   # usado pelo botão do aplicativo
        atual = ler(AQUI / "config.json", {}).get("hunt", {}).get("local", "")
        jogo = catalogo(atualizar=catalogo_velho())
        est = estimativas_completas(salvar_banco=True)
        jogo, fichas = dados_da_lista(jogo, ler(FICHAS, {}))
        cacadas = [{"nome": n, **i, "xp": round(est.get(n, {}).get("xp", 0)),
                    "saldo": round(est.get(n, {}).get("saldo", 0)),
                    "risco": est.get(n, {}).get("risco", False),
                    "coerencia": est.get(n, {}).get("coerencia")}
                   for n, i in sorted(jogo.items(), key=lambda x: x[1]["ordem"])]
        print(json.dumps({"atual": atual, "cacadas": cacadas, "fichas": fichas}, ensure_ascii=False))
    elif comando in ("mostrar", "aplicar") and resto:          # idem; código de saída 1 = não pode
        ok, saida = (mostrar if comando == "mostrar" else aplicar)(resto[0])
        print(json.dumps(saida, ensure_ascii=False) if comando == "mostrar" else saida)
        sys.exit(0 if ok else 1)
    elif comando == "comparar":
        comparar()
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
