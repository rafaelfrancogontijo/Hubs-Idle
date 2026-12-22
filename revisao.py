"""Revisão do banco a cada 10 dias (balanceamentos mudam o jogo): relê no jogo, compara e anota o que mudou.

Confere: resistências dos monstros (Bestiary), mana/recarga/level das ações (builder, sem salvar nada) e os
monstros de cada boss. O valor antigo fica guardado em conhecimento/revisoes/.
Arma: o jogo não escreve o elemento na ficha, então não dá para reler; o relatório lembra de medir.

Uso: python revisao.py              (tudo; só com os quatro na cidade)
     python revisao.py monstros     (só o Bestiary; pode com a caçada rodando)
"""
import json
import re
import sys
import time
from pathlib import Path

import banco
import conjunto as k
import fraquezas
import proficiencia

AQUI = Path(__file__).parent
ESTADO = AQUI / "conhecimento" / "revisao.json"
PASTA = AQUI / "conhecimento" / "revisoes"
DIAS = 10
ESCOLHAS = r"""[...document.querySelectorAll('.action-choice')].map(e => e.innerText.replace(/\s+/g, ' ').trim())"""
ABAS = r"""[...document.querySelectorAll('.action-tabs button, .action-tabs [role=tab]')].map(b => b.innerText.trim())"""


def vencida():
    if (AQUI / "party.json").exists():       # outra party: o banco é do jogo, quem revisa é a principal (ela recebe cópia)
        return False
    try:
        ultima = json.loads(ESTADO.read_text(encoding="utf-8"))["ultima"]
    except (OSError, ValueError, KeyError):
        return True
    return time.time() - ultima >= DIAS * 86400


def carregar(nome):
    return json.loads((AQUI / nome).read_text(encoding="utf-8"))


def salvar(nome, dados):
    (AQUI / nome).write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")


def monstros(p, mudancas):
    dados = carregar("bosses.json")
    em_uso = {m for grupo in ("bosses", "locais") for lista in dados.get(grupo, {}).values() for m in lista}
    nomes = sorted(m for m in em_uso if not m.startswith("mapa de "))   # o Bestiary inteiro levaria 20 min
    lidos = fraquezas.resistencias(p, nomes)
    faltam = sorted({m for g in ("bosses", "locais") for l in dados.get(g, {}).values() for m in l
                     if m not in dados["monstros"] and not m.startswith("mapa de ")})
    lidos.update(fraquezas.resistencias(p, faltam) if faltam else {})
    for nome, novo in lidos.items():
        if not novo:                          # não achei na tela: mantém o anotado
            continue
        velho = dados["monstros"].get(nome)
        if velho != novo:
            difs = ", ".join(f"{e} {(velho or {}).get(e, '—')}% -> {v}%" for e, v in novo.items() if (velho or {}).get(e) != v)
            mudancas.append(f"monstro {nome}: {'anotado agora: ' if not velho else ''}{difs}")
            dados["monstros"][nome] = novo
    salvar("bosses.json", dados)
    return len([n for n, v in lidos.items() if v])


def ficha_da_acao(texto):
    """'TPersonagem MS 170 de mana · 4s level 28' -> ('TPersonagem MS', '170 de mana · 4s level 28')."""
    m = re.match(r"^(.*?) (\d[\d.]* de mana.*)$", texto)
    return (m.group(1), m.group(2)) if m else (texto, "")


def acoes(abas_do_jogo, mudancas):
    """Só na cidade: abre o builder, olha a lista de ações e cancela (nada é salvo)."""
    skills, lidas = carregar("skills.json"), 0
    for c, p in abas_do_jogo.items():
        usado = k.em_uso(p)
        k.abrir(p, usado)
        k.abrir_slot(p, 0)
        catalogo = skills.setdefault(c, {}).setdefault("catalogo", {})
        for aba in p.js(ABAS):
            p.js("[...document.querySelectorAll('.action-tabs button, .action-tabs [role=tab]')].find(b => b.innerText.trim() === %s)?.click()"
                 % json.dumps(aba))
            time.sleep(1)
            novas = p.js(ESCOLHAS)
            if not novas:
                continue
            antes = dict(map(ficha_da_acao, catalogo.get(aba, [])))
            for nome, valor in map(ficha_da_acao, novas):
                lidas += 1
                if antes and nome not in antes:
                    mudancas.append(f"{c}: ação nova: {nome} ({valor})")
                elif antes and antes[nome] != valor:
                    mudancas.append(f"{c}: {nome}: {antes[nome]} -> {valor}")
            catalogo[aba] = novas
        k.fechar(p)
        k.usar(p, usado)
    salvar("skills.json", skills)
    return lidas


def rodar(b, so_monstros=False):
    mudancas, feito = [], []
    na_cidade = not any(e["cacando"] for e in b.estados().values())
    if not so_monstros and not na_cidade:
        b.log("revisão do banco: só com os quatro na cidade")
        return
    feito.append(f"{monstros(b.abas['EK'], mudancas)} monstros relidos")
    if not so_monstros:
        dados = carregar("bosses.json")
        fraquezas.acrescentar(dados, fraquezas.monstros_dos_bosses(b.abas["EK"]))
        salvar("bosses.json", dados)
        monstros(b.abas["EK"], mudancas)      # monstros que só apareceram agora
        feito.append(f"{acoes(b.abas, mudancas)} ações relidas")
        armas = {c: proficiencia.ler(b.abas[c]) for c in b.abas}
        mudancas += [f"arma anotada: {a}" for a in proficiencia.anotar({c: v for c, v in armas.items() if v})]
        ESTADO.write_text(json.dumps({"ultima": time.time()}), encoding="utf-8")
    PASTA.mkdir(parents=True, exist_ok=True)
    texto = "\n".join([f"# Revisão {time.strftime('%d/%m/%Y %H:%M')}", ", ".join(feito), "",
                       "## Mudou", *([f"- {m}" for m in mudancas] or ["- nada"]), "",
                       "## Conferir na caçada",
                       "- Arma cujos perks não dizem um elemento só: medir com varinhas.py ou olhar a cor."])
    (PASTA / f"{time.strftime('%Y-%m-%d_%H%M')}.md").write_text(texto, encoding="utf-8")
    banco.gerar()
    b.log(f"revisão do banco: {', '.join(feito)}; {len(mudancas)} mudança(s)")
    for m in mudancas[:20]:
        b.log(f"AVISO revisão: {m}")


if __name__ == "__main__":
    import hunt
    sys.stdout.reconfigure(encoding="utf-8")
    bot = hunt.Hunt(print)
    bot.log = print
    bot.conectar()
    rodar(bot, so_monstros=sys.argv[1:2] == ["monstros"])
