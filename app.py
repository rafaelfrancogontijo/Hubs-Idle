"""Janela do bot: abrir liga o ciclo Hunt; fechar leva os quatro à cidade e põe para treinar."""
import subprocess
import sys
import threading
import tkinter as tk
import urllib.request
from pathlib import Path
import time

from cdp import Pagina, listar_paginas
from hunt import BOTAO, Hunt
from painel import Painel

AQUI = Path(__file__).parent


def porta_aberta():
    try:
        urllib.request.urlopen("http://127.0.0.1:9222/json/version", timeout=2)
        return True
    except OSError:
        return False


def preparar_idle_labs(log):
    if porta_aberta():
        return True
    log("abrindo o Idle Labs...")
    r = subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", str(AQUI / "abrir_idle_labs.ps1")],
                       capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(30):
        time.sleep(2)
        if porta_aberta():
            time.sleep(20)
            for alvo in listar_paginas():
                Pagina(alvo["webSocketDebuggerUrl"]).js(BOTAO % '"Jogar"')
            time.sleep(20)
            return True
    log("Não consegui controlar o Idle Labs. Se ele já estava aberto, feche-o e abra o bot de novo. "
        + (r.stdout + r.stderr).strip()[:200])
    return False


def main():
    janela = tk.Tk()
    painel = Painel(janela)
    if "--ver" in sys.argv:                      # só olhar: não liga o bot nem toca no jogo
        janela.title("Huntera Bot (só visualização)")
        janela.mainloop()
        return
    botao = tk.Button(painel.rodape, text="Desligar (cidade + treino)", relief="flat", bg="#3a2530", fg="#ffb4b4",
                      activebackground="#52303f", activeforeground="#ffd6d6", font=("Segoe UI", 10, "bold"), pady=8)
    botao.pack(fill="x")
    bot = Hunt(lambda linha: None)               # o painel lê o hunt.log

    def trabalhar():
        try:
            if preparar_idle_labs(bot.log):
                bot.rodar()
        except Exception as erro:
            bot.log(f"ERRO: {erro}")

    trabalho = threading.Thread(target=trabalhar)

    def desligar():
        bot.parar.set()
        botao.config(state="disabled", text="Desligando: voltando à cidade e colocando para treinar...")

    def vigiar():
        if bot.parar.is_set() and not trabalho.is_alive():
            janela.destroy()
            return
        janela.after(500, vigiar)

    botao.config(command=desligar)
    janela.protocol("WM_DELETE_WINDOW", desligar)
    trabalho.start()
    vigiar()
    janela.mainloop()


if __name__ == "__main__":
    main()
