"""Ultimate Healing do ED e do MS em todos os conjuntos: HP <= 99% (dono, 22/12: se a vida baixou, o escudo acabou).

Uso: python cura_magos.py     (só com os magos fora de luta; pausa o bot enquanto edita e devolve depois)
"""
import ctypes
import json
import subprocess
import sys
import time

import cdp
import cofre
import conjunto as k
import escudo
from bosses import VIDA
from motor import escudo as m

ALVO = 99
PRONTO = f"Você HP menor ou igual a {ALVO} %"
# o passo dos botões não chega em 99: escreve o número no campo quando os botões não bastam
DIGITAR = """((v) => { const i = document.querySelector('.action-condition-row .condition-value'); if (!i) return false;
  if (+i.value !== v) { i.value = v; i.dispatchEvent(new Event('input', {bubbles: true})); i.dispatchEvent(new Event('change', {bubbles: true})); }
  return +i.value === v; })(%d)"""


def bots():
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Where-Object {$_.CommandLine -match 'bot_hub'} | ForEach-Object ProcessId"],
                       capture_output=True, text=True)
    return [int(x) for x in r.stdout.split()]


def pausar(pids, sim):
    for pid in pids:
        h = ctypes.windll.kernel32.OpenProcess(0x0800, False, pid)
        getattr(ctypes.windll.ntdll, "NtSuspendProcess" if sim else "NtResumeProcess")(h)
        ctypes.windll.kernel32.CloseHandle(h)


def casas(p):
    return [i for i, n in enumerate(k.grade(p) or []) if n.strip().lower() == "ultimate healing"]      # a runa (cura o aliado) fica como está


def arrumar(p, c, nome):
    k.fechar(p)
    k.abrir(p, nome)
    mudou = []
    for i in casas(p):
        k.abrir_slot(p, i)
        antes = p.js(m.CONDICOES) or []
        if antes == [PRONTO] or not (len(antes) <= 1 and all(x.startswith("Você HP menor") for x in antes)):
            if antes != [PRONTO]:
                print(f"{c}: {nome}: regra diferente, não mexi: {antes}", flush=True)
            p.js("document.querySelector('.action-close')?.click()")
            time.sleep(0.3)
            continue
        k.ligar(p, True)
        p.js(m.LIMPAR_CONDICOES)
        time.sleep(0.3)
        p.js(m.NOVA_CONDICAO)
        time.sleep(0.3)
        p.js(m.PREENCHER_CONDICAO % (json.dumps("health"), ALVO))
        time.sleep(0.3)
        p.js(DIGITAR % ALVO)
        time.sleep(0.3)
        ficou = p.js(m.CONDICOES) or []
        k.confirmar_slot(p)
        mudou.append(f"{antes} -> {ficou}")
    if mudou:
        ok = k.gravar(p, nome)
        print(f"{c}: {nome}: {'; '.join(mudou)}{'' if ok else '  NÃO SALVOU'}", flush=True)
    k.fechar(p)
    return bool(mudou)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    abas = {}
    for i in cdp.listar_paginas(9223):
        p = cdp.Pagina(i["webSocketDebuggerUrl"], timeout=60)
        abas[p.js("sessionStorage.getItem('hub_conta')")] = p
    pids = bots()
    pausar(pids, True)
    try:
        for c in ("ED", "MS"):
            p = abas[c]
            if p.js(VIDA)["luta"]:
                print(f"{c}: em luta, não mexi", flush=True)
                continue
            usado = k.em_uso(p)
            for nome in [n for n in escudo.nomes(p) if not n.startswith("─")]:
                if sys.argv[1:] and nome not in sys.argv[1:]:
                    continue
                if p.js(VIDA)["luta"]:
                    print(f"{c}: entrou em luta, parei", flush=True)
                    break
                if arrumar(p, c, nome) and k.usar(p, nome):
                    cofre.anotar_codigo(p, c, nome)          # o código guardado tem de ser o novo
            k.usar(p, "Default")
            k.usar(p, usado)
    finally:
        pausar(pids, False)
        print("bot liberado", pids, flush=True)
