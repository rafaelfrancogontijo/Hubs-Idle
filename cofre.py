"""Códigos (HB1) dos conjuntos de skills: copiar, guardar e importar, sem usar a área de transferência do Windows."""
import json
import time
from pathlib import Path

import arquivo_seguro
import conjunto as k

ARQUIVO = Path(__file__).parent / "conhecimento" / "conjuntos.json"
FORA = ("copy", "import", "save", "delete", "clear", "builder")
FECHAR_DIALOGO = r"""(() => { const t = [...document.querySelectorAll('textarea')].find(e => (e.placeholder || '').includes('HB1') && e.getBoundingClientRect().width);
  let w = t; while (w && ![...w.querySelectorAll('button')].some(b => b.innerText.trim() === 'Cancelar')) w = w.parentElement;
  [...(w?.querySelectorAll('button') || [])].find(b => b.innerText.trim() === 'Cancelar')?.click(); })()"""


def ler():
    return arquivo_seguro.ler(ARQUIVO, {"codigos": {}, "boss": {}})


def gravar(dados):
    arquivo_seguro.gravar(ARQUIVO, dados)


def _acao(p, valor):
    p.js(f"(() => {{ const s = {k.SELETOR}; s.value = '{valor}'; s.dispatchEvent(new Event('change', {{bubbles: true}})); }})()")
    time.sleep(1.2)


def nomes(p):
    for tentativa in range(3):                  # a barra de conjuntos demora a aparecer depois de recarregar
        if p.js(f"!!{k.SELETOR}"):
            break
        time.sleep(2)
    else:
        raise RuntimeError("a barra de conjuntos não apareceu na tela")
    return p.js(f"[...{k.SELETOR}.options].filter(o => !{json.dumps(list(FORA))}.includes(o.value) && !o.disabled).map(o => o.text)")


def copiar(p):
    """Código do conjunto em uso."""
    p.js("window.__codigo = null; window.__orig ||= navigator.clipboard.writeText.bind(navigator.clipboard);"
         " navigator.clipboard.writeText = t => { window.__codigo = t; return Promise.resolve(); }")
    _acao(p, "copy")
    codigo = p.js("window.__codigo")
    p.js("navigator.clipboard.writeText = window.__orig")
    return codigo if codigo and "HB1:" in codigo else None


def importar(p, nome, codigo):
    """Cria o conjunto a partir do código guardado. True se ele passou a existir."""
    _acao(p, "import")
    ok = p.js("""((codigo, nome) => { const t = [...document.querySelectorAll('textarea')].find(e => (e.placeholder || '').includes('HB1') && e.getBoundingClientRect().width);
      if (!t) return false; const por = (e, v) => { e.value = v; e.dispatchEvent(new Event('input', {bubbles: true})); e.dispatchEvent(new Event('change', {bubbles: true})); };
      por(t, codigo); let w = t; while (w && !w.querySelector('input')) w = w.parentElement; const i = w?.querySelector('input'); if (i) por(i, nome);
      return true; })(%s, %s)""" % (json.dumps(codigo), json.dumps(nome)))
    if ok:
        time.sleep(0.8)
        p.js("""(() => { let w = [...document.querySelectorAll('textarea')].find(e => (e.placeholder || '').includes('HB1') && e.getBoundingClientRect().width);
          while (w && ![...w.querySelectorAll('button')].some(b => b.innerText.trim() === 'Importar')) w = w.parentElement;
          [...(w?.querySelectorAll('button') || [])].find(b => b.innerText.trim() === 'Importar')?.click(); })()""")
        for _ in range(12):
            time.sleep(1)
            if nome in nomes(p):
                return True
    p.js(FECHAR_DIALOGO)
    return False


def disponivel(p, c, nome):
    """Se já existe, só usa; se não, importa o código guardado."""
    if nome in nomes(p):
        return True
    codigo = ler()["codigos"].get(c, {}).get(nome)
    return bool(codigo) and importar(p, nome, codigo)


def anotar_codigo(p, c, nome):
    """Guarda o código do conjunto 'nome', que precisa estar em uso."""
    if k.em_uso(p) == nome and (codigo := copiar(p)):
        with arquivo_seguro.travado(ARQUIVO):           # ED e MS anotam ao mesmo tempo
            dados = ler()
            dados["codigos"].setdefault(c, {})[nome] = codigo
            gravar(dados)


def venceu(boss, barras):
    """barras = {char: [caminho, luta]} que derrotaram o boss."""
    with arquivo_seguro.travado(ARQUIVO):
        dados = ler()
        dados["boss"][boss] = barras
        gravar(dados)


def guardar_todos(b, chars):
    """Anota o código de cada conjunto existente e volta ao que estava em uso."""
    novos = {}
    for c in chars:
        p, antes, feitos = b.abas[c], k.em_uso(b.abas[c]), 0
        for nome in nomes(p):
            if k.usar(p, nome) and (codigo := copiar(p)):
                novos.setdefault(c, {})[nome] = codigo
                feitos += 1
        k.usar(p, antes)
        b.log(f"{c}: {feitos} códigos de conjunto guardados")
    with arquivo_seguro.travado(ARQUIVO):               # lê na hora de gravar: não apaga o que outro anotou
        dados = ler()
        for c, codigos in novos.items():
            dados["codigos"].setdefault(c, {}).update(codigos)
        gravar(dados)

