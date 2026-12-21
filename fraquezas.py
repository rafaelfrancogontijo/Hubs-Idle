"""Só lê: monstros de cada boss disponível e as resistências de cada um (Bestiary).

Uso: python fraquezas.py          (coleta no EK e grava bosses.json e PLANO_BOSSES.md)
     python fraquezas.py --plano  (só refaz o plano a partir do bosses.json)
Porcentagem = quanto do dano o monstro recebe (110% é fraqueza, 25% é resistência).
"""
import json
import sys
import time
from pathlib import Path

from explorar import contas

AQUI = Path(__file__).parent
BOSSES = ["Jaul", "Plagueroot", "Malofur Mangrinder", "Maxxenius", "Alptramun", "Izcandar The Banished",
          "Deathstrike", "Gnomevil", "Scarlett Etzel", "Timira the Many-Headed", "Grand Master Oberon",
          "The Lord of the Lice", "Plagirath", "Zamulosh", "Mazoran", "The Shatterer", "Razzagorn"]
try:                  # bosses novos que o dono liberou na janela "Bosses" do Hub (conhecimento/bosses_escolha.json)
    import json as _json
    BOSSES += [n for n in _json.loads((AQUI / "conhecimento" / "bosses_escolha.json").read_text(encoding="utf-8")).get("novos", [])
               if n not in BOSSES]
except (OSError, ValueError):
    pass
EMPATE = 5   # diferença (em pontos) até a qual os dois elementos valem juntos

CLICAR_TEXTO = r"""((onde, texto) => { const b = [...document.querySelectorAll(onde)].find(
  e => e.getBoundingClientRect().width && e.innerText.trim() === texto); if (!b) return false; b.click(); return true; })(%s, %s)"""
ABRIR_BOSS = r"""((nome) => { const b = [...document.querySelectorAll('.hunt-window button, [class*=window] button')].find(
  e => e.getBoundingClientRect().width && e.innerText.split('\n').some(l => l.replace('BOOSTADO', '').trim() === nome));
  if (!b) return false; b.click(); return true; })(%s)"""
TEXTO = r"""[...document.querySelectorAll('[class*=window]')].filter(e => e.getBoundingClientRect().width && /Antes de partir/.test(e.innerText))
  .map(e => e.innerText)[0] || ''"""
BUSCAR = r"""(() => { const w = document.querySelector('.cyclopedia-window');
  const i = [...w.querySelectorAll('input')].find(e => e.getBoundingClientRect().width); if (!i) return false;
  i.focus(); i.select(); return true; })()"""
ABRIR_BICHO = r"""((nome) => { const w = document.querySelector('.cyclopedia-window');
  const e = [...w.querySelectorAll('button, li, article, [role=button]')].find(e => e.getBoundingClientRect().width
    && e.innerText.split('\n').some(l => l.trim().toLowerCase() === nome.toLowerCase()));
  if (!e) return false; e.click(); return true; })(%s)"""
RESISTENCIAS = r"""Object.fromEntries([...document.querySelectorAll('.cyclopedia-window .cyc-element')]
  .filter(e => e.getBoundingClientRect().width)
  .map(e => [e.querySelector('.cyc-element-label').innerText.trim(), parseInt(e.querySelector('em').innerText)]))"""


def clicar(p, onde, texto):
    return p.js(CLICAR_TEXTO % (json.dumps(onde), json.dumps(texto)))


def monstros_dos_bosses(p):
    achados = {}
    if not clicar(p, "button", "Bosses"):
        p.js("document.querySelector('#nav-start-hunt').click()")
        time.sleep(2)
        clicar(p, "button", "Bosses")
    time.sleep(2)
    for boss in BOSSES:
        if not p.js(ABRIR_BOSS % json.dumps(boss)):
            print(f"{boss}: não abri")
            continue
        time.sleep(1.5)
        texto = p.js(TEXTO)
        miolo = texto.partition("Abates necessários")[2].partition("Acesso")[0].partition("Derrote antes")[0].partition("Chave")[0]
        achados[boss] = [l.strip() for l in miolo.split("\n") if l.strip() and l.strip() != "Pronto"
                         and not l.strip()[0].isdigit()]
        print(boss, "->", ", ".join(achados[boss]) or "sem monstros listados")
        p.js("[...document.querySelectorAll('button')].find(e => e.innerText.includes('Voltar para os bosses'))?.click()")
        time.sleep(1)
    clicar(p, "button", "Fechar")
    return achados


def resistencias(p, nomes):
    p.js("document.querySelector('#nav-cyclopedia').click()")
    time.sleep(2)
    saida = {}
    for nome in nomes:
        clicar(p, ".cyclopedia-window button", "BOSSTIARY")   # trocar de aba volta o Bestiary ao início
        time.sleep(0.5)
        clicar(p, ".cyclopedia-window button", "BESTIARY")
        time.sleep(1)
        if not p.js(BUSCAR):
            print("sem campo de busca no Bestiary")
            break
        p.chamar("Input.insertText", text=nome)
        time.sleep(1.5)
        if p.js(ABRIR_BICHO % json.dumps(nome)):
            time.sleep(1.5)
            saida[nome] = p.js(RESISTENCIAS)
        print(nome, saida.get(nome, "não achei"))
    p.js("document.querySelector('.cyclopedia-window button[aria-label=Fechar]')?.click()")
    return saida


def media(monstros, tabela):
    conhecidos = [tabela[m] for m in monstros if tabela.get(m)]
    if not conhecidos:
        return None
    return {k: round(sum(r.get(k, 100) for r in conhecidos) / len(conhecidos)) for k in conhecidos[0]}


def dupla(m, a, b):
    if abs(m[a] - m[b]) <= EMPATE:
        return f"{a} + {b}"
    return a if m[a] > m[b] else b


def plano(dados):
    linhas = ["# Plano dos bosses (pelas resistências dos monstros do caminho)", "",
              f"Média dos monstros de cada boss. 'A + B' = diferença de até {EMPATE} pontos.",
              "Mecânicas de cura ou morte instantânea NÃO aparecem no jogo: conferir com o dono antes.",
              "'SD?' = os monstros do caminho resistem bem a morte (menos de 75%): confirmar se o boss aceita SD.", "",
              "| Boss | Fogo | Energia | Gelo | Terra | Sagrado | Físico | Morte | MS | ED | RP | Runa no caminho | Runa no boss |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for boss, monstros in dados["bosses"].items():
        m = media(monstros, dados["monstros"])
        if not m:
            linhas.append(f"| {boss} | sem monstros |" + " |" * 10 + " SD (confirmar) |")
            continue
        runa = max(("Fogo", "Energia", "Gelo", "Terra"), key=m.get)
        boss_runa = "SD" if m["Morte"] >= 75 else f"SD? (morte {m['Morte']}%)"
        rp = "divine missile" if m["Sagrado"] > m["Físico"] else "ethereal spear"
        linhas.append(f"| {boss} | {m['Fogo']} | {m['Energia']} | {m['Gelo']} | {m['Terra']} | {m['Sagrado']} | "
                      f"{m['Físico']} | {m['Morte']} | {dupla(m, 'Fogo', 'Energia')} | {dupla(m, 'Gelo', 'Terra')} | {rp} | {runa} | {boss_runa} |")
    return "\n".join(linhas) + "\n"


def acrescentar(banco, lidos):
    """O banco só cresce: boss sem monstros nesta leitura mantém o que já estava anotado."""
    for boss, monstros in lidos.items():
        if monstros or boss not in banco["bosses"]:
            banco["bosses"][boss] = monstros
    return sorted({m for lista in banco["bosses"].values() for m in lista
                   if not banco["monstros"].get(m) and not m.startswith("mapa de ")})


if __name__ == "__main__":
    arquivo = AQUI / "bosses.json"
    if "--plano" not in sys.argv:
        p = contas()["EK"]
        try:
            banco = json.loads(arquivo.read_text(encoding="utf-8"))
        except FileNotFoundError:
            banco = {"bosses": {}, "monstros": {}}
        novos = acrescentar(banco, monstros_dos_bosses(p))     # só pesquisa no Bestiary quem ainda não está no banco
        if novos:
            banco["monstros"].update(resistencias(p, novos))
        arquivo.write_text(json.dumps(banco, ensure_ascii=False, indent=1), encoding="utf-8")
    texto = plano(json.loads(arquivo.read_text(encoding="utf-8")))
    (AQUI / "PLANO_BOSSES.md").write_text(texto, encoding="utf-8")
    print(texto)
