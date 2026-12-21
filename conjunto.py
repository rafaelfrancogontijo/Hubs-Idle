"""Cria e edita o conjunto de boss pelo builder. Só salva quando o botão diz o nome do conjunto certo."""
import json
import time

SELETOR = "document.querySelector('.hud-preset-select')"
ABERTO = "!!(document.querySelector('.action-builder')?.getBoundingClientRect().width)"


def em_uso(p):
    return p.js(f"(s => s.options[s.selectedIndex].text)({SELETOR})")


def opcoes(p):
    return p.js(f"[...{SELETOR}.options].map(o => o.text)")


def usar(p, nome):
    """Troca a barra em uso pelo conjunto pedido."""
    if em_uso(p) == nome:
        return True
    disparar = """((nome) => { const s = %s; const o = [...s.options].find(o => o.text === nome); if (!o) return false;
      s.value = o.value; s.dispatchEvent(new Event('change', {bubbles: true})); return true; })(%s)""" % (SELETOR, json.dumps(nome))
    ok = p.js(disparar)
    if not ok:
        return False
    for tentativa in range(50):                 # confirma rápido via polling (até ~7.5s)
        time.sleep(0.15)
        if em_uso(p) == nome:
            return True
        if tentativa % 10 == 9:
            p.js(disparar)
    return em_uso(p) == nome


def salvar_como(p, nome):
    p.js(f"(() => {{ const s = {SELETOR}; s.value = 'save'; s.dispatchEvent(new Event('change', {{bubbles: true}})); }})()")
    time.sleep(1.5)
    if not p.js("""(() => { const i = [...document.querySelectorAll('input')].find(e => e.placeholder === 'ex.: Bosses' && e.getBoundingClientRect().width);
      if (!i) return false; i.focus(); i.select(); return true; })()"""):
        return False
    p.chamar("Input.insertText", text=nome)
    time.sleep(0.5)
    p.js("""(() => { let w = [...document.querySelectorAll('input')].find(e => e.placeholder === 'ex.: Bosses');
      while (w && ![...w.querySelectorAll('button')].some(b => b.innerText.trim() === 'Salvar')) w = w.parentElement;
      [...w.querySelectorAll('button')].find(b => b.innerText.trim() === 'Salvar').click(); })()""")
    for _ in range(12):                       # a lista pode demorar a atualizar em aba escondida
        time.sleep(1)
        if nome in opcoes(p):
            return True
    return False


def abrir(p, nome):
    if not p.js(ABERTO):
        p.js(f"(() => {{ const s = {SELETOR}; s.value = 'builder'; s.dispatchEvent(new Event('change', {{bubbles: true}})); }})()")
        p.esperar(ABERTO, timeout=3.0, intervalo=0.15)
    p.js("""((nome) => { const e = [...document.querySelectorAll('.action-builder-set-list > *')].find(e => e.innerText.split('\\n')[0].trim() === nome);
      (e?.querySelector('.action-builder-set') || e)?.click(); })(%s)""" % json.dumps(nome))
    time.sleep(0.4)


def grade(p):
    return p.js("[...document.querySelectorAll('.action-builder-grid [data-builder-slot]')].map(e => e.title)")


def abrir_slot(p, n):
    p.js(f"document.querySelector('.action-builder-grid [data-builder-slot=\"{n}\"]').click()")
    p.esperar("!!document.querySelector('.action-close')", timeout=2.5, intervalo=0.15)


def regra(p):
    """Texto do editor aberto: se a ação está ligada e quais condições tem."""
    return p.js("(() => { const e = document.querySelector('.action-enabled input'); const c = document.querySelector('.action-conditions');"
                " return {ligada: e ? e.checked : null, condicoes: (c?.innerText || '').replace(/\\s+/g, ' ')}; })()")


def escolher(p, aba, acao):
    p.js("[...document.querySelectorAll('.action-tabs button, .action-tabs [role=tab]')].find(b => b.innerText.trim() === %s)?.click()" % json.dumps(aba))
    time.sleep(1)
    ok = p.js("""((n) => { const e = [...document.querySelectorAll('.action-choice')].find(e => e.querySelector('.action-choice-name')?.innerText.trim() === n);
      if (!e) return false; e.click(); return true; })(%s)""" % json.dumps(acao))
    time.sleep(1)
    return ok


def ligar(p, ligada):
    p.js("(() => { const e = document.querySelector('.action-enabled input'); if (e && e.checked !== %s) e.click(); })()" % json.dumps(ligada))
    time.sleep(0.5)


def confirmar_slot(p):
    p.js("document.querySelector('.action-editor-buttons .action-save, button.action-save')?.click()")
    time.sleep(1.2)
    p.js("document.querySelector('.action-close')?.click()")
    time.sleep(0.5)


def gravar(p, nome):
    texto = p.js("document.querySelector('.action-builder-save')?.innerText.trim()") or ""
    if texto != f"Salvar em {nome}":
        return False
    p.js("document.querySelector('.action-builder-save').click()")
    time.sleep(2)
    return True


def fechar(p):
    fechou = p.js("""(() => { const a = document.querySelector('.action-close');
      const b = document.querySelector('.action-builder-cancel');
      if (!a && !b && !(document.querySelector('.action-builder')?.getBoundingClientRect().width)) return false;
      a?.click(); b?.click(); return true; })()""")
    if fechou:
        p.esperar(f"!({ABERTO})", timeout=1.5, intervalo=0.15)
