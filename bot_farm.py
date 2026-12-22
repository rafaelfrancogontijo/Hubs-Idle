"""Bot da party secundária: por enquanto só a conta FARM, caçando sozinha. Independe do bot principal (bot_hub.py).

Liga pelo Hub ("Ligar bot da FARM") ou: pythonw bot_farm.py
Desliga com calma: criar conhecimento\\parar_farm.flag (sai da caçada, treina e para; 1 a 2 min).
Configuração: farm.json. Registro: farm.log. Processo: conhecimento\\farm.pid. Trava: porta 9230 (a do principal é 9229).

O que faz: lê a tela, fecha avisos e a tela de morte, pega a recompensa diária, caça o local do farm.json,
despacha o loot com a carga alta, treina com a stamina baixa e volta a caçar com ela cheia.
O que NÃO faz (ainda): comprar bless, mexer em equipamento/conjunto/imbuement, bosses, bônus da Twitch.
Equipamento, runas e conjunto da FARM ficam como o dono deixou.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import socket
import sys
import threading
import time

os.environ.setdefault("HUNTERA_PORTA", "9223")
import cdp                                              # noqa: E402  (a porta vem antes do cdp)
from anuncios import bloquear                           # noqa: E402
from cacar import iniciar                               # noqa: E402
from despachar import despachar                         # noqa: E402
from explorar import acordar                            # noqa: E402
from recompensa import pegar_recompensa                 # noqa: E402
from retirar import fechar_janelas                      # noqa: E402
import hunt as H                                        # noqa: E402  (só as leituras de tela: ESTADO, BOTAO, JOGAR, ...)

AQUI = pathlib.Path(__file__).parent
CONF = AQUI / "farm.json"
LOG = AQUI / "farm.log"
PARAR = AQUI / "conhecimento" / "parar_farm.flag"
PID = AQUI / "conhecimento" / "farm.pid"
ESTADO_ARQ = AQUI / "conhecimento" / "farm_estado.json"
PADRAO = {
    "nome": "Conta FARM",             # como aparece no cabeçalho do jogo
    "vocacao": "EK",                   # para a recompensa diária (EK = espada de treino)
    "local": "Brimstone Cave",
    "dificuldade": "maxima",
    "treino": "Sword Fighting",
    "stamina_baixa_horas": 0.34,
    "stamina_cheia_horas": 11.9,
    "despachar_com_carga": 0.8,
}
LIMITE_RECONEXAO = 15 * 60


def carregar_conf() -> dict:
    try:
        return {**PADRAO, **json.loads(CONF.read_text(encoding="utf-8"))}
    except (FileNotFoundError, ValueError):
        return dict(PADRAO)


class BotFarm:
    def __init__(self) -> None:
        self.parar = threading.Event()
        self.conf = carregar_conf()
        self.p = None
        self.treinando = False
        self.sem_local_avisado = False
        self.caido_desde = None
        self.espera_despacho = 0.0

    def log(self, texto: str) -> None:
        linha = f"{time.strftime('%d/%m %H:%M:%S')}  {texto}"
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(linha + "\n")

    def tentar(self, descricao, funcao, *args):
        try:
            return funcao(*args)
        except (Exception, SystemExit) as erro:
            self.log(f"AVISO: {descricao}: {erro}")
            return None

    # ---------- conexão ----------
    def conectar(self) -> None:
        nome = self.conf["nome"].upper()
        for alvo in cdp.listar_paginas():
            pagina = cdp.Pagina(alvo["webSocketDebuggerUrl"])
            cab = (pagina.js("document.querySelector('.header-character-id')?.innerText") or "").upper()
            if nome in cab:
                try:
                    acordar(pagina)                      # aba escondida congela: trata como ativa
                except RuntimeError as erro:
                    self.log(f"AVISO: não consegui acordar a tela: {erro}")
                self.p = pagina
                return
            pagina.fechar()
        raise RuntimeError(f"não achei a conta {self.conf['nome']} logada no Hub")

    # ---------- telas ----------
    def fechar_popups(self) -> None:
        p = self.p
        for _ in range(3):
            r = p.js(H.SAIR_DA_MORTE)                    # nunca "Levantar juntos"
            if not r:
                break
            self.log(f"tela de morte: {r}")
            time.sleep(0.5)
        if p.js(H.BOTAO % json.dumps("Voltar para o mundo")):
            self.log("fechei o replay da morte")
        if p.js(H.BOTAO % json.dumps("Continuar")):
            self.log("fechei o relatório de fim de caçada")
        r = pegar_recompensa(self.conf["vocacao"], p)
        if r != "sem recompensa":
            self.log(f"recompensa diária: {r}")

    def sair_da_cacada(self) -> bool:
        p = self.p
        for _ in range(3):
            p.js("(() => { const b = document.querySelector('#nav-leave-hunt'); if (b && b.getBoundingClientRect().width) b.click(); })()")
            if p.esperar("!document.querySelector('#nav-leave-hunt') || !document.querySelector('#nav-leave-hunt').getBoundingClientRect().width",
                         timeout=8.0, intervalo=0.25):
                return True
        return False

    def skill_do_treino(self) -> str:
        """A escolha "Arma do knight" do Hub para a FARM vale por cima do farm.json."""
        import bosses
        tipo = bosses.tipo_arma_ek("farm", "") if self.conf.get("vocacao") == "EK" else ""
        return bosses.TREINO_EK.get(tipo, self.conf["treino"])

    def treinar(self) -> None:
        skill = self.skill_do_treino()
        p = self.p
        fechar_janelas(p)
        p.js("document.querySelector('#nav-start-hunt')?.click()")
        time.sleep(2)
        p.js(H.BOTAO % json.dumps("Treino"))
        time.sleep(2)
        p.js("""(() => { const b = [...document.querySelectorAll('button')].find(
          e => e.innerText.trim() === %s && e.getBoundingClientRect().width); b && b.click(); })()""" % json.dumps(skill))
        time.sleep(1)
        ok = p.js(H.BOTAO % json.dumps("Iniciar treino"))
        self.log(f"treino de {skill}: {'iniciado' if ok else 'NÃO iniciou, confira'}")
        time.sleep(1)
        p.js(H.BOTAO % json.dumps("Fechar"))
        self.treinando = bool(ok)

    def despachar_na_cacada(self) -> None:
        p = self.p
        if time.time() < self.espera_despacho or not p.js(H.DESPACHO_PRONTO):
            return
        self.log("carga alta: despachando")
        if not p.js(H.DESPACHAR_NA_CACADA):
            self.log("AVISO: o botão de despacho sumiu; o loot fica na Mochila")
            return
        time.sleep(2)
        r = p.js(H.CONFIRMAR_DESPACHO)
        self.log(f"despacho na caçada: {r}")
        if r == "indisponível":
            self.espera_despacho = time.time() + 600
        p.js("document.querySelector('#quick-sell-close, .quick-sell-cancel')?.click()")

    # ---------- um passo ----------
    def passo(self) -> int:
        p = self.p
        self.conf = carregar_conf()
        c = self.conf
        self.tentar("aviso patrocinado", bloquear, p)
        e = p.js(H.ESTADO)
        self.tentar("estado", lambda: ESTADO_ARQ.write_text(json.dumps({"hora": time.time(), "estado": e}, ensure_ascii=False), encoding="utf-8"))
        if e.get("reconectando"):                        # o personagem segue jogando no servidor: não mexe
            self.caido_desde = self.caido_desde or time.time()
            if time.time() - self.caido_desde < LIMITE_RECONEXAO:
                return 20
        else:
            self.caido_desde = None
        if e["stamina"] is None:                         # carregando ou parado na tela de personagem
            if p.js(H.JOGAR):
                self.log("entrando no jogo")
            else:
                self.log("AVISO: não leio a tela da FARM")
            return 30

        pasta = PARAR.parent
        if (pasta / "treinar_farm.flag").exists():       # botão do Hub: treinar na cidade até encher
            (pasta / "treinar_farm.flag").unlink(missing_ok=True)
            self.log("o dono pediu treino na cidade")
            if e["cacando"]:
                if self.sair_da_cacada():
                    time.sleep(3)
                    self.fechar_popups()
            self.treinar()
            self.treinando = True
            return 60
        if (pasta / "cacar_farm.flag").exists():         # botão do Hub: caçar (cancela o treino)
            (pasta / "cacar_farm.flag").unlink(missing_ok=True)
            self.log("o dono pediu para caçar")
            self.treinando = False

        if e["cacando"]:
            self.treinando = False
            if e["stamina"] <= c["stamina_baixa_horas"]:
                self.log(f"stamina em {e['stamina']:.1f}h: saindo para treinar")
                if self.sair_da_cacada():
                    time.sleep(3)
                    self.fechar_popups()
                    self.treinar()
                else:
                    self.log("AVISO: não consegui sair da caçada")
                return 120
            if (e["carga"] or 0) >= c["despachar_com_carga"]:
                self.despachar_na_cacada()
            return 30

        if not e["na_cidade"]:                           # tela em transição
            return 20
        self.fechar_popups()
        minimo = c["stamina_cheia_horas"] if self.treinando or e["stamina"] <= c["stamina_baixa_horas"] else 0
        if e["stamina"] < minimo:
            if not self.treinando:
                self.treinar()
            return 300
        self.treinando = False
        m = re.match(r"(\d+)/(\d+)", str(e.get("bless") or ""))     # a FARM tem 5 bless, as outras 7: vale "tudo cheio"
        if m and m[1] != m[2]:                           # morreu: bless acabou. Não compro (decisão do dono); treina até ele resolver
            self.log(f"PARADO: bless incompletas ({e['bless']}). Compre e eu continuo; enquanto isso a FARM treina.")
            self.treinar()
            return 600
        self.tentar("despacho na cidade", lambda: self.log(f"despacho na cidade: {despachar(p)}"))
        if not c.get("local"):
            if not self.sem_local_avisado:
                self.sem_local_avisado = True
                self.log("AVISO: farm.json sem 'local': a FARM não sai para caçar")
            return 300
        nivel = iniciar({"FARM": p}, c["local"], c["dificuldade"].capitalize(), "FARM", ("Iniciar caçada", "Iniciar com o time"))
        if nivel:
            self.log(f"caçada iniciada: {c['local']} ({nivel})")
            return 45
        self.log(f"AVISO: não consegui iniciar a caçada em {c['local']}")
        return 120

    def esperar(self, segundos: float) -> None:
        fim = time.time() + segundos
        while time.time() < fim and not self.parar.is_set():
            time.sleep(1)

    def rodar(self) -> None:
        self.log("bot da FARM ligado")
        H.acordado(True)
        while not self.parar.is_set():
            try:
                self.conectar()
                break
            except (Exception, SystemExit) as erro:
                self.log(f"AVISO: {erro}; tento de novo em 1 min")
                self.esperar(60)
        while not self.parar.is_set():
            try:
                espera = self.passo()
            except (Exception, SystemExit) as erro:
                self.log(f"ERRO: {erro}")
                espera = 60
                self.tentar("reconectar", self.conectar)
            self.esperar(espera)
        if self.p is not None:
            self.log("desligando: cidade e treino")
            self.tentar("sair da caçada", self.sair_da_cacada)
            time.sleep(3)
            self.tentar("popups", self.fechar_popups)
            self.tentar("treino", self.treinar)
        self.log("bot da FARM desligado")
        H.acordado(False)


def vigiar_parada(bot: BotFarm) -> None:
    while not PARAR.exists():
        time.sleep(2)
    PARAR.unlink(missing_ok=True)
    bot.parar.set()


def main() -> None:
    trava = socket.socket()
    try:
        trava.bind(("127.0.0.1", 9230))                  # um bot da FARM por vez
    except OSError:
        sys.exit("o bot da FARM já está ligado")
    PARAR.unlink(missing_ok=True)
    PID.write_text(str(os.getpid()), encoding="utf-8")
    bot = BotFarm()
    threading.Thread(target=vigiar_parada, args=(bot,), daemon=True).start()
    bot.rodar()
    PID.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
