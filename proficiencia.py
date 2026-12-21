"""Só lê a aba Proficiência: que armas cada char já usou e de que elemento são os perks de cada uma.

Só clica na LISTA de armas (.prof-row). Nunca nos perks: ativar custa gold.
Uso: python proficiencia.py            (os quatro; grava conhecimento/proficiencia.json)
     python proficiencia.py ED MS
"""
import json
import re
import sys
import time
from pathlib import Path

from explorar import contas

ARQUIVO = Path(__file__).parent / "conhecimento" / "proficiencia.json"
ABERTA = r"""[...document.querySelectorAll('*')].some(e => e.children.length === 0 && e.textContent.trim() === 'Detalhes do Personagem' && e.getBoundingClientRect().width)"""
ABA = r"""(() => { if (document.querySelector('button.prof-row')?.getBoundingClientRect().width) return true;
  const b = [...document.querySelectorAll('button, [role=tab], a, div, span')].find(e => e.getBoundingClientRect().width && /^Profici.ncia\s*\d*$/.test(e.innerText.trim()));
  if (!b) return false; b.click(); return true; })()"""
ARMAS = r"""[...document.querySelectorAll('button.prof-row')].map(b => b.getAttribute('aria-label')).filter(t => !/N.vel 0\//.test(t))"""
ESCOLHER = r"""((t) => { const b = [...document.querySelectorAll('button.prof-row')].find(e => e.getAttribute('aria-label') === t); b?.click(); return !!b; })(%s)"""
DETALHE = r"""((nome) => { let j = [...document.querySelectorAll('*')].find(e => e.children.length === 0 && /perks escolhidos/.test(e.textContent) && e.getBoundingClientRect().width);
  while (j && !(j.innerText.includes(nome) && /Level 1/.test(j.innerText))) j = j.parentElement;
  return j && !j.querySelector('button.prof-row') ? j.innerText.replace(/\s+/g, ' ') : ''; })(%s)"""
FECHAR = r"""(() => { const t = [...document.querySelectorAll('*')].find(e => e.children.length === 0 && e.textContent.trim() === 'Detalhes do Personagem' && e.getBoundingClientRect().width);
  let j = t; while (j && ![...j.querySelectorAll('button')].some(b => b.innerText.trim() === '×')) j = j.parentElement;
  [...(j?.querySelectorAll('button') || [])].find(b => b.innerText.trim() === '×')?.click(); })()"""
ELEMENTOS = ("Gelo", "Energia", "Terra", "Fogo", "Sagrado", "Morte")


def elemento(texto):
    """O elemento que os perks citam, se for um só. None se nenhum ou mais de um."""
    citados = {e for e in ELEMENTOS if re.search(rf"\bde {e}\b", texto)}
    return citados.pop() if len(citados) == 1 else None


def anotar(tudo):
    """Acrescenta ao armas.json as armas cujos perks citam um elemento só. Nunca troca o que já estava medido."""
    destino = ARQUIVO.parent / "armas.json"
    armas = json.loads(destino.read_text(encoding="utf-8"))
    novas = []
    for lidas in tudo.values():
        for nome, a in lidas.items():
            if a["elemento"] and nome not in armas:
                armas[nome] = a["elemento"]
                novas.append(f"{nome}: {a['elemento']}")
    destino.write_text(json.dumps(armas, ensure_ascii=False, indent=1), encoding="utf-8")
    return novas


def ler(p):
    if not p.js(ABERTA):                      # o botão abre e fecha: com a ficha aberta, não clicar
        p.js("document.querySelector('#nav-character')?.click()")
        time.sleep(2)
    if not p.js(ABA):
        return None
    time.sleep(1.5)
    saida = {}
    for rotulo in p.js(ARMAS):
        nome = rotulo.split(" · ")[0]
        p.js(ESCOLHER % json.dumps(rotulo))
        time.sleep(0.8)
        texto = p.js(DETALHE % json.dumps(nome))
        saida[nome] = {"rotulo": rotulo, "elemento": elemento(texto), "perks": texto}
    p.js(FECHAR)
    return saida


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    abas = contas()
    try:
        tudo = json.loads(ARQUIVO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        tudo = {}
    for c in sys.argv[1:] or ["EK", "RP", "ED", "MS"]:
        lido = ler(abas[c])
        if lido is None:
            print(f"{c}: não achei a aba Proficiência", flush=True)
            continue
        tudo[c] = lido
        for nome, a in lido.items():
            print(f"{c}: {nome}: {a['elemento'] or '—'} ({a['rotulo'].split(' · ', 1)[1]}; texto {len(a['perks'])})", flush=True)
    ARQUIVO.write_text(json.dumps(tudo, ensure_ascii=False, indent=1), encoding="utf-8")
    print("anotadas agora:", ", ".join(anotar(tudo)) or "nenhuma")
