"""O líder (EK) inicia a caçada do config.json com o grupo. Uso: python cacar.py"""
import json
from pathlib import Path

from cdp import juntos
from explorar import contas
from retirar import fechar_janelas

BOTAO = r"""(() => { const b = [...document.querySelectorAll('button')].find(
  e => e.innerText.trim() === %s && e.getBoundingClientRect().width); if (!b) return false; b.click(); return true; })()"""
CARTAO = r"""(() => { const b = [...document.querySelectorAll('button.hunt-catalog-card')].find(
  e => e.innerText.includes(%s) && e.getBoundingClientRect().width); if (!b) return false; b.click(); return true; })()"""


MAIS_DIFICIL = r"""(() => { const b = [...document.querySelectorAll('button.hunt-tier')].filter(
  e => e.getBoundingClientRect().width && !e.disabled).pop(); if (!b) return null; b.click(); return b.innerText.split('\n')[0].trim(); })()"""


def iniciar(abas, local, dificuldade, lider="EK", botoes=("Iniciar com o time",)):
    """True se o convite foi enviado; para no primeiro passo que não aparecer.

    Quem dá a chamada é o líder da party (o botão "Iniciar com o time" só vale na aba dele)."""
    juntos(abas.values(), fechar_janelas)
    p = abas[lider]
    passos = [
        ("abrir caçadas", "(() => { document.querySelector('#nav-start-hunt')?.click(); return true; })()"),
        ("aba Caçadas", r"""(() => { const v = [...document.querySelectorAll('button')].find(e => /Voltar para os bosses|Sair da sala/.test(e.innerText) && e.getBoundingClientRect().width); v?.click();
          const b = [...document.querySelectorAll('button')].find(e => e.innerText.trim() === 'Caçadas' && e.getBoundingClientRect().width); b?.click(); return !!b; })()"""),
        (local, CARTAO % json.dumps(local)),
    ]
    for nome, js in passos:
        if not p.esperar(js, timeout=3.0, intervalo=0.15):
            print(f"não achei: {nome}")
            return False
    p.esperar("!!document.querySelector('button.hunt-tier')", timeout=3.0, intervalo=0.15)
    # "maxima": o último botão de nível é o mais difícil (os nomes e a quantidade mudam de uma caçada para outra)
    if dificuldade.lower() == "maxima":
        dificuldade = p.js(MAIS_DIFICIL)
    elif not p.js(BOTAO % json.dumps(dificuldade)):
        dificuldade = None
    if not dificuldade:
        print("não achei o nível de dificuldade")
        return False
    if not p.esperar(f"document.body.innerText.includes({json.dumps(f'{local} · {dificuldade}')})", timeout=3.0, intervalo=0.15):
        print("o rodapé não confirma o local e a dificuldade")
        return False
    for nome in botoes:                  # sozinho o botão se chama "Iniciar caçada"; em party, "Iniciar com o time"
        if p.js(BOTAO % json.dumps(nome)):
            return dificuldade           # o nível vai para o registro
    return False


if __name__ == "__main__":
    hunt = json.loads(Path(__file__).with_name("config.json").read_text(encoding="utf-8"))["hunt"]
    print("iniciada:", iniciar(contas(), hunt["local"], hunt["dificuldade"].capitalize()))
