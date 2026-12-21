"""Só lê: nome e quantidade de cada item da Bolsa.

Dispara os eventos de mouse dentro da página (sem mover o ponteiro e sem clicar): leva menos de 1s,
mesmo com a aba escondida.
"""
import json
import pathlib
import time

from explorar import contas
from motor import inventario as _inv

JS = _inv._LER_SLOTS_JS % ("'.inventory-ONDE .slot'", 450, "false", "false")


def bolsa(pagina):
    return _inv.ler_bolsa(pagina)


def equipados(pagina):
    return _inv.ler_equipados(pagina)


def mochila(pagina):
    return _inv.ler_mochila(pagina)


# Arrastar e soltar do próprio jogo (os slots são "draggable"): origem na Mochila, destino num vazio da Bolsa.
ARRASTAR = r"""((n) => {
  const cheios = [...document.querySelectorAll('.inventory-backpack .slot')].filter(s => s.querySelector('canvas') && s.getBoundingClientRect().width);
  const origem = cheios[n], destino = [...document.querySelectorAll('.inventory-satchel .slot')].find(s => !s.querySelector('canvas'));
  if (!origem || !destino) return false;
  const dados = new DataTransfer();
  const evento = (alvo, tipo) => alvo.dispatchEvent(new DragEvent(tipo, {bubbles: true, cancelable: true, dataTransfer: dados}));
  evento(origem, 'dragstart'); evento(destino, 'dragenter'); evento(destino, 'dragover'); evento(destino, 'drop'); evento(origem, 'dragend');
  return true; })(%d)"""


MOVER_TUDO = r"""(() => { const b = [...document.querySelectorAll('button')].find(e =>
  /^Mover tudo/.test(e.innerText.trim()) && e.getBoundingClientRect().width); if (b) b.click(); return !!b; })()"""


def devolver(pagina, nomes):
    """O contrário de guardar: tira da Bolsa para a Mochila o que é para vender."""
    movidos = []
    js = ARRASTAR.replace("inventory-backpack", "inventory-X").replace("inventory-satchel", "inventory-backpack").replace("inventory-X", "inventory-satchel")
    for _ in range(20):
        itens = bolsa(pagina)
        n = next((i for i, item in enumerate(itens) if item["nome"].lower() in nomes), None)
        if n is None or not pagina.js(js % n):
            break
        time.sleep(1)
        pagina.js(MOVER_TUDO)
        time.sleep(1.5)
        if len(bolsa(pagina)) >= len(itens):
            break
        movidos.append(f"{itens[n]['qtd']}x {itens[n]['nome']}")
    return movidos


def guardar(pagina, nomes):
    """Passa da Mochila para a Bolsa (que não entra no despacho) os itens da lista. Devolve o que moveu."""
    movidos = []
    if not nomes:
        return movidos
    for _ in range(20):
        itens = mochila(pagina)
        n = next((i for i, item in enumerate(itens) if item["nome"].lower() in nomes), None)
        if n is None or not pagina.js(ARRASTAR % n):
            break
        time.sleep(1)
        pagina.js(MOVER_TUDO)                       # pilhas abrem o menu "Mover tudo"
        time.sleep(1.5)
        if len(mochila(pagina)) >= len(itens):      # não saiu da Mochila: não insistir
            break
        movidos.append(f"{itens[n]['qtd']}x {itens[n]['nome']}")
    return movidos


EMPILHAR = r"""((de, para) => {
  const cheios = [...document.querySelectorAll('.inventory-satchel .slot')].filter(s => s.querySelector('canvas') && s.getBoundingClientRect().width);
  const origem = cheios[de], destino = cheios[para];
  if (!origem || !destino) return false;
  const dados = new DataTransfer();
  const evento = (alvo, tipo) => alvo.dispatchEvent(new DragEvent(tipo, {bubbles: true, cancelable: true, dataTransfer: dados}));
  evento(origem, 'dragstart'); evento(destino, 'dragenter'); evento(destino, 'dragover'); evento(destino, 'drop'); evento(origem, 'dragend');
  return true; })(%d, %d)"""


def juntar(pagina):
    """Junta pilhas iguais na Bolsa. Item usado não empilha e fica onde está. Devolve os nomes juntados."""
    juntados, desistidos = [], set()
    for _ in range(20):
        itens = bolsa(pagina)
        lugares = {}
        for i, item in enumerate(itens):
            if item["nome"] and not item["usado"]:
                lugares.setdefault(item["nome"], []).append(i)
        par = next(((n, v) for n, v in lugares.items() if len(v) > 1 and n not in desistidos), None)
        if not par or not pagina.js(EMPILHAR % (par[1][1], par[1][0])):
            break
        time.sleep(1)
        pagina.js(MOVER_TUDO)
        time.sleep(1.5)
        if len(bolsa(pagina)) >= len(itens):        # não empilha (arma repetida, por exemplo)
            desistidos.add(par[0])
        else:
            juntados.append(par[0])
    return juntados


if __name__ == "__main__":
    tudo = {c: bolsa(p) for c, p in contas().items()}
    pathlib.Path("bolsas.json").write_text(json.dumps(tudo, ensure_ascii=False, indent=1), encoding="utf-8")
    for c in ("EK", "RP", "ED", "MS"):
        print(c, "|", "; ".join(f"{i['nome'] or '?'} x{i['qtd']}" for i in tudo.get(c, [])) or "bolsa não visível")
