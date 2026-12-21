"""Modelo local (Ollama) para telas que as regras não previram.

O modelo só descreve a tela e escolhe entre botões inofensivos; o código recusa o resto.
"""
import base64
import json
import os
import subprocess
import time
import urllib.request

API = os.environ.get("HUNTERA_OLLAMA_API", "http://127.0.0.1:11434").rstrip("/")
MODELO = os.environ.get("HUNTERA_OLLAMA_MODELO", "qwen3.5:9b")
OLLAMA = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe")

# Nada que compre, venda, apague, imbua ou confirme entra nesta lista.
SEGUROS = ["Continuar", "Fechar", "Cancelar", "OK", "Ok", "Entendi", "Jogar", "Entrar",
           "Reconectar", "Tentar novamente", "Agora não"]

BOTOES = r"""((seguros) => {
  return [...document.querySelectorAll('button')].map((b, i) => ({i, b}))
    .filter(({b}) => { const r = b.getBoundingClientRect(); if (!r.width || b.disabled) return false;
      const t = (b.innerText.trim() || b.getAttribute('aria-label') || '');
      if (!seguros.includes(t)) return false;
      // só o que está por cima: um botão coberto por outra janela não conta
      const topo = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return b.contains(topo); })
    .map(({i, b}) => { const janela = b.closest('[role=dialog], [class*=window], [class*=modal]');
      return {i, texto: b.innerText.trim() || b.getAttribute('aria-label'),
              janela: (janela?.innerText || '').replace(/\s+/g, ' ').slice(0, 120)}; });
})(%s)"""


def _pedir(caminho, corpo=None, espera=120):
    pedido = urllib.request.Request(API + caminho, json.dumps(corpo).encode() if corpo else None,
                                    {"Content-Type": "application/json"})
    with urllib.request.urlopen(pedido, timeout=espera) as r:
        return json.load(r)


def garantir_servidor():
    try:
        _pedir("/api/tags", espera=3)
        return
    except OSError as erro:
        local = API.startswith("http://127.0.0.1") or API.startswith("http://localhost") or API.startswith("https://127.0.0.1") or API.startswith("https://localhost")
        if not local:
            raise RuntimeError(f"Ollama remoto inacessível em {API}: {erro}") from erro
    subprocess.Popen([OLLAMA, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(20):
        time.sleep(1)
        try:
            _pedir("/api/tags", espera=3)
            return
        except OSError:
            pass
    raise RuntimeError("o Ollama não respondeu")


def decidir(imagem_png, botoes, motivo):
    """Devolve (descrição da tela, índice na lista de botões ou -1)."""
    garantir_servidor()
    lista = "\n".join(f"{n}: {b['texto']}  (janela: {b['janela']})" for n, b in enumerate(botoes)) or "nenhum"
    pergunta = (
        "Você ajuda um bot do jogo Huntera. O bot travou: " + motivo + ".\n"
        "Olhe a tela. Descreva em uma frase curta, em português, o que está impedindo o jogo.\n"
        "Depois escolha o número do botão que fecha o obstáculo, ou -1 se nenhum ajuda.\n"
        "Botões disponíveis:\n" + lista)
    formato = {"type": "object", "required": ["tela", "botao"],
               "properties": {"tela": {"type": "string"}, "botao": {"type": "integer"}}}
    resposta = _pedir("/api/chat", {
        "model": MODELO, "stream": False, "think": False, "format": formato, "keep_alive": "5m",
        "options": {"temperature": 0, "num_ctx": 8192},
        "messages": [{"role": "user", "content": pergunta, "images": [base64.b64encode(imagem_png).decode()]}],
    }, espera=240)
    dados = json.loads(resposta["message"]["content"])
    n = dados.get("botao", -1)
    return str(dados.get("tela", "")), n if 0 <= n < len(botoes) else -1


# o modelo pode levar minutos: no clique, o botão daquele índice tem de ser o mesmo, visível e na mesma janela
CLICAR_CONFERIDO = r"""((alvo) => {
  const b = document.querySelectorAll('button')[alvo.i]; if (!b || b.disabled) return false;
  const r = b.getBoundingClientRect(); if (!r.width) return false;
  const texto = b.innerText.trim() || b.getAttribute('aria-label') || '';
  const janela = (b.closest('[role=dialog], [class*=window], [class*=modal]')?.innerText || '').replace(/\s+/g, ' ').slice(0, 120);
  const semNumeros = s => s.replace(/\d+/g, '');                 // contagem regressiva não é outra janela
  if (texto !== alvo.texto || semNumeros(janela) !== semNumeros(alvo.janela)) return false;
  if (!b.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2))) return false;
  b.click(); return true;
})(%s)"""


def destravar(pagina, motivo):
    """Pergunta ao modelo e clica só se ele escolher um botão seguro. Devolve um texto para o log."""
    # aba escondida no Hub: o print sai preto/vazio e o modelo inventa janelas (dono, 21/12). Sem print confiável, não pergunto nem clico.
    if pagina.js("document.visibilityState") != "visible":
        return "IA não chamada: a aba está escondida no Hub (o print sairia vazio)"
    botoes = pagina.js(BOTOES % json.dumps(SEGUROS))
    tela, n = decidir(pagina.screenshot(), botoes, motivo)
    if n < 0:
        return f"IA viu: {tela} | nada clicado"
    if not pagina.js(CLICAR_CONFERIDO % json.dumps(botoes[n])):
        return f"IA viu: {tela} | a tela mudou enquanto eu pensava: não cliquei"
    return f"IA viu: {tela} | cliquei em '{botoes[n]['texto']}'"
