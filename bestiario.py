"""Só lê: anota no bosses.json as resistências de TODOS os monstros do Bestiary (só os que faltam).

Uso: python bestiario.py [CHAR]     (padrão MS; grava a cada 15, pode parar e continuar depois)
"""
import json
import sys
import time

import fraquezas
from explorar import contas

ARQUIVO = fraquezas.AQUI / "bosses.json"
NOMES = r"""[...document.querySelectorAll('.cyclopedia-window .cyc-entry-card .cyc-entry-name')].map(e => e.innerText.trim())"""
PROXIMA = r"""(() => { const b = [...document.querySelectorAll('.cyclopedia-window button')].find(e => e.innerText.trim() === '›'); if (!b || b.disabled) return false; b.click(); return true; })()"""


def listar(p):
    p.js("document.querySelector('#nav-cyclopedia').click()")
    time.sleep(2)
    fraquezas.clicar(p, ".cyclopedia-window button", "BOSSTIARY")
    time.sleep(0.5)
    fraquezas.clicar(p, ".cyclopedia-window button", "BESTIARY")
    time.sleep(1.5)
    nomes = []
    for _ in range(40):
        novos = [n for n in p.js(NOMES) if n not in nomes]
        if not novos:
            break
        nomes += novos
        if not p.js(PROXIMA):
            break
        time.sleep(0.8)
    p.js("document.querySelector('.cyclopedia-window button[aria-label=Fechar]')?.click()")
    return nomes


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    p = contas()[sys.argv[1] if sys.argv[1:] else "MS"]
    todos = listar(p)
    banco = json.loads(ARQUIVO.read_text(encoding="utf-8"))
    faltam = [n for n in todos if not banco["monstros"].get(n)]
    print(f"{len(todos)} no Bestiary, {len(faltam)} a ler", flush=True)
    for i in range(0, len(faltam), 15):
        lidos = fraquezas.resistencias(p, faltam[i:i + 15])
        banco = json.loads(ARQUIVO.read_text(encoding="utf-8"))
        banco["monstros"].update({k: v for k, v in lidos.items() if v})
        ARQUIVO.write_text(json.dumps(banco, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"guardados {len(banco['monstros'])}", flush=True)
