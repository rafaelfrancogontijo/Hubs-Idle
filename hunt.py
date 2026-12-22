"""Ciclo Hunt: prepara na cidade, caça, vigia e repete.

Uso: python hunt.py --estado    (só lê e mostra o que faria)
     python hunt.py             (roda o ciclo; Ctrl+C volta à cidade e treina)
"""
import ctypes
import json
import re
import sys
import threading
import time
from pathlib import Path

import obstaculos
try:
    import ia                          # só na versão privada: a pública não tem IA
except ImportError:
    ia = None
import ajustes
import arquivo_seguro
import imbuir
import vigia
import pendencias
import raros
import registro
from anuncios import bloquear, bloquear_app
from cacar import iniciar
from cdp import juntos
import comprar as comprar_mod
from comprar import abrir_item, comprar
from despachar import despachar
from explorar import bless_completas, CLICAR, contas
from explorar import CHARS as NOMES          # nome do personagem de cada conta
from explorar import TIME, TODOS
from itens import devolver, bolsa, equipados, guardar, juntar, mochila
from recompensa import pegar_recompensa
from retirar import fechar_janelas, guardar_excesso, retirar
from sair import sair
from motor import checklist as checklist_motor
from motor import defesa as defesa_motor
from motor import imbuements as imbu_motor
from motor import escolha_imbu
from motor import inventario as inv_motor
from motor import maquina as maquina_motor

AQUI = Path(__file__).parent
CHARS = TIME                    # as funções logadas (EK, RP, ED, MS); muda em conectar()
LIMITE_RECONEXAO = ajustes.numero("reconexao_minutos", 15) * 60      # segundos esperando o cliente reconectar antes de agir
TREINO = {"EK": "Sword Fighting", "RP": "Distance Fighting", "ED": "Magic Level", "MS": "Magic Level"}


def treino_de(c):
    """A skill do treino; a do EK segue a arma escolhida no Hub."""
    if c == "EK":
        import bosses
        return bosses.TREINO_EK[bosses.tipo_arma_ek()]
    return TREINO[c]


ESTADO = r"""(() => {
  const vis = s => [...document.querySelectorAll(s)].find(e => e.getBoundingClientRect().width);
  const peso = document.querySelector('.inventory-capacity strong')?.title.match(/([\d.]+) de ([\d.]+)/);
  const stamina = vis('.hud-stamina-clock')?.innerText.match(/(\d+):(\d+)/);
  return {
    cacando: !!vis('#nav-leave-hunt'), na_cidade: !!vis('.hud-temple') && !vis('#nav-leave-hunt'),
    carga: peso ? +peso[1] / +peso[2] : null,
    stamina: stamina ? +stamina[1] + +stamina[2] / 60 : null,
    bless: document.querySelector('.hud-bag-blessings')?.innerText.trim() || null,
    twitch: ['loot', 'follow', 'stamina'].filter(b => document.querySelector('.hud-status-twitch-' + b)),
    party: document.querySelectorAll('.party-stamina-row').length,   // vale mesmo com a janela fechada
    reconectando: [...document.querySelectorAll('div,span,p,h1,h2,h3')].some(e => !e.children.length && /^Conexão perdida/.test(e.innerText || '') && e.getBoundingClientRect().width),
  };
})()"""
BOTAO = r"""(() => { const b = [...document.querySelectorAll('button')].find(
  e => e.innerText.trim() === %s && e.getBoundingClientRect().width && !e.disabled); if (!b) return false; b.click(); return true; })()"""
LIGAR_RATEIO = r"""(() => { const b = [...document.querySelectorAll('button')].find(
  e => /rateio|ratear/i.test(e.innerText) && !/^parar/i.test(e.innerText.trim()) && e.getBoundingClientRect().width);
  if (!b) return ''; const t = b.innerText.trim(); b.click(); return t; })()"""
DESPACHAR_NA_CACADA = r"""(() => { const b = document.querySelector('#nav-hunt-quick-sell');
  if (!b || !b.getBoundingClientRect().width || b.disabled) return false; b.click(); return true; })()"""
# o título do botão diz "(pronto em 13:52)" enquanto recarrega (1x por hora; com premium, a cada 30 min)
DESPACHO_PRONTO = r"""(() => { const b = document.querySelector('#nav-hunt-quick-sell');
  return !!b && !!b.getBoundingClientRect().width && !b.disabled && !/pronto em/i.test(b.title); })()"""
CONFIRMAR_DESPACHO = r"""(() => { const b = document.querySelector('.quick-sell-confirm');
  if (!b || b.disabled) { document.querySelector('#quick-sell-close, .quick-sell-cancel')?.click(); return 'indisponível'; }
  const t = b.innerText.trim(); b.click(); return t; })()"""
# um passo por vez até o vídeo do canal ficar aberto (sem ele o jogo não dá o bônus)
ABRIR_TV = r"""(() => { const vis = e => !!e && e.getBoundingClientRect().width > 0;
  const w = document.querySelector('.twitch-window'); const encolher = w?.querySelector('.twitch-mini-toggle');
  if (vis(document.querySelector('iframe[src*="twitch.tv"]'))) { if (vis(encolher) && encolher.getAttribute('aria-label') === 'Minimizar') encolher.click(); return 'aberto'; }
  if (!vis(w)) { const n = document.querySelector('#nav-twitch'); if (!n) return 'sem botão'; n.click(); return 'abri a janela'; }
  const ver = w.querySelector('.twitch-watch');
  if (vis(ver) && /assistir/i.test(ver.textContent)) { ver.click(); return 'pedi o vídeo'; }
  if (vis(encolher)) { encolher.click(); return 'expandi'; }
  return 'sem botão'; })()"""
JOGAR = r"""(() => { const b = [...document.querySelectorAll('button')].find(
  e => /^jogar$/i.test(e.innerText.trim()) && e.getBoundingClientRect().width); if (!b) return false; b.click(); return true; })()"""
# Sair da tela de morte sem pagar nada (nunca "Levantar juntos").
SAIR_DA_MORTE = r"""(() => { const vis = e => e.getBoundingClientRect().width;
  const c = [...document.querySelectorAll('.text-prompt-dialog button')].find(e => vis(e) && e.innerText.trim() === 'Desistir');
  if (c) { c.click(); return 'confirmei a saída'; }
  const b = [...document.querySelectorAll('.death-overlay button, .death-stage button')].find(e => vis(e) && e.innerText.trim() === 'Desistir da run');
  if (b) { b.click(); return 'saí da run'; } return ''; })()"""
CONVIDAR = r"""((n) => new Promise(ok => { document.querySelector('.context-backdrop')?.click();
  if (!document.querySelector('.friends-window')?.getBoundingClientRect().width) document.querySelector('#nav-friends').click();
  const fim = performance.now() + 2500, ch = new MessageChannel(); let ultimo = 0;
  const tentar = () => { const agora = performance.now();
    if (agora - ultimo < 50) return ch.port2.postMessage(0); ultimo = agora;
    const e = [...document.querySelectorAll('.friends-entry')].find(x => x.title.includes(n));
    if (!e) return agora < fim ? ch.port2.postMessage(0) : ok('sem amigo');
    const r = e.getBoundingClientRect(); e.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, cancelable: true, button: 2, clientX: r.x + 20, clientY: r.y + 8}));
    const b = [...document.querySelectorAll('.friends-context-menu *')].find(x => x.textContent.trim() === 'Convidar para a party');
    if (!b) return agora < fim ? ch.port2.postMessage(0) : ok('sem opção');
    b.click(); ok('convidei'); };
  ch.port1.onmessage = tentar; ch.port2.postMessage(0); }))(%s)"""
# a lista de amigos é de um lado só: o líder adiciona pelo nome, o outro não precisa aceitar
TEM_AMIGO = r"""((n) => { if (!document.querySelector('.friends-window')?.getBoundingClientRect().width) document.querySelector('#nav-friends')?.click();
  return [...document.querySelectorAll('.friends-entry')].some(e => e.title.includes('falar com ' + n + ' ')); })(%s)"""
ADICIONAR_AMIGO = r"""((n) => { const i = document.querySelector('.friends-search input'); if (!i) return false; i.value = n;
  i.dispatchEvent(new Event('input', {bubbles: true})); document.querySelector('.friends-search button[type=submit]').click(); return true; })(%s)"""
ENTRAR_NA_PARTY = r"""(() => { const b = [...document.querySelectorAll('.invite-footer button')].find(e => e.innerText.trim() === 'ENTRAR');
  if (!b) return false; b.click(); return true; })()"""
ABRIR_PARTY = r"""(() => { if (!document.querySelector('.party-window')?.getBoundingClientRect().width) document.querySelector('#nav-party')?.click(); })()"""
# Só clicado logo depois de o EK propor algo. "Seguir o líder": os três seguem o EK.
ACEITAR = r"""(() => { const vis = e => e.getBoundingClientRect().width; let n = 0;
  const m = [...document.querySelectorAll('button')].find(e => vis(e) && /^seguir o l.der$/i.test(e.innerText.trim())); if (m) { m.click(); n++; }
  const a = [...document.querySelectorAll('.invite-footer button')].find(e => vis(e) && e.innerText.trim() === 'ACEITAR'); if (a) { a.click(); n++; }
  return n; })()"""
# RP, ED e MS seguem o EK; o EK ataca o mais próximo. Devolve o alvo anterior se precisou mudar.
ALVO = r"""((querido) => { const s = [...document.querySelectorAll('select')].find(s => [...s.options].some(o => o.text === 'Mais próximo'));
  if (!s) return ''; const o = [...s.options].find(o => o.text === querido); if (!o) return 'SEM ' + querido;
  if (s.value === o.value) return ''; const antes = s.options[s.selectedIndex]?.text || ''; s.value = o.value; s.dispatchEvent(new Event('change', {bubbles: true})); return antes; })(%s)"""
# Sem isto os três não entram na sala de boss: o jogo não manda convite, só quem aceita tudo entra.
ACEITAR_TUDO = r"""(async () => { // setTimeout é freado em aba escondida: espera por MessageChannel
  const pausa = ms => new Promise(r => { const fim = performance.now() + ms, c = new MessageChannel(); c.port1.onmessage = () => performance.now() < fim ? c.port2.postMessage(0) : r(); c.port2.postMessage(0); });
  const chave = () => document.querySelector('.party-follow-switch');
  if (!document.querySelector('.party-window')?.getBoundingClientRect().width) document.querySelector('#nav-party')?.click();
  for (let i = 0; i < 40 && !chave(); i++) await pausa(150);
  if (!chave()) return 'sem a chave';
  for (let t = 0; t < 3 && chave()?.dataset.on !== '1'; t++) { chave().click(); for (let i = 0; i < 10 && chave()?.dataset.on !== '1'; i++) await pausa(150); }
  return chave()?.dataset.on || ''; })()"""
SAIR_DA_PARTY = r"""(() => { const b = document.querySelector('button.party-leave'); if (!b || !b.getBoundingClientRect().width) return false; b.click(); return true; })()"""
CARTAO_COIN = r"""(() => { const e = [...document.querySelectorAll('button,div')].filter(
  e => e.getBoundingClientRect().width && /Troque coins por gold/.test(e.innerText || '')).pop();
  if (!e) return false; (e.closest('button') || e).click(); return true; })()"""
OFERTA_COIN = r"""(() => { let r = [...document.querySelectorAll('.market-take.buy')].find(e => e.getBoundingClientRect().width);
  while (r && (r.innerText.match(/\d{1,3}(\.\d{3})+/g) || []).length < 2) r = r.parentElement;
  return r ? r.innerText : ''; })()"""


def carregar_config():
    return json.loads((AQUI / "config.json").read_text(encoding="utf-8"))


def acordado(ligado):
    """Enquanto o bot roda o Windows não dorme sozinho (não muda nenhuma configuração do PC)."""
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if ligado else 0x80000000)
    except (AttributeError, OSError):
        pass


def compras_pendentes():
    try:
        return json.loads((AQUI / "conhecimento" / "compras_pendentes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def gravar_pendentes(dados):
    (AQUI / "conhecimento" / "compras_pendentes.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")


class Hunt:
    def __init__(self, avisar=print):
        self.avisar_tela = avisar
        self.parar = threading.Event()
        self._log_lock = threading.Lock()
        self._imbue_lock = threading.Lock()
        self.alvo_imbu = {}                     # char -> ("boss", nome) enquanto prepara um boss
        self.detalhe_imbu, self.dono_imbu = {}, {}
        self.protecao_antes = {}               # o que o boss perigoso tirou do lugar, por char
        self.destinos_vistos = set()          # itens cujo destino no despacho já li nesta sessão
        self.cfg = carregar_config()
        self.abas = {}
        self.mortes = {}
        self.inicio_sessao = time.time()

    def log(self, texto):
        linha = f"{time.strftime('%d/%m %H:%M:%S')}  {texto}"
        with self._log_lock:
            with open(AQUI / "hunt.log", "a", encoding="utf-8") as f:
                f.write(linha + "\n")
            self.avisar_tela(linha)

    def conectar(self):
        self.abas = contas()
        # o time é escolhido ao ligar o bot e não encolhe sozinho: se uma conta sumir depois, espero ela voltar
        esperado = getattr(self, "time_do_bot", None) or [c for c in TODOS if c in self.abas]
        if not esperado:
            raise RuntimeError("nenhuma conta logada (EK, RP, ED ou MS)")
        faltando = [c for c in esperado if c not in self.abas]
        if faltando:
            raise RuntimeError(f"contas não encontradas: {', '.join(faltando)}")
        if not getattr(self, "time_do_bot", None):
            fora = [c for c in TODOS if c not in esperado]
            self.log(f"time: {', '.join(f'{c} ({NOMES[c]})' for c in esperado)}" + (f"; sem {', '.join(fora)}" if fora else ""))
        self.time_do_bot = esperado
        CHARS[:] = esperado

    def lider(self):
        """Quem chama: o da configuração se estiver no time; senão EK, depois os magos, por último o RP."""
        preferido = self.cfg["hunt"].get("lider", "EK")
        return preferido if preferido in CHARS else next(c for c in ("EK", "ED", "MS", "RP") if c in CHARS)

    def seguidores(self):
        return [c for c in CHARS if c != self.lider()]

    def pode_fazer_bosses(self):
        """Os bosses foram montados para os quatro e para as armas do dono: fora disso o risco de morte é alto."""
        return self.preparo_completo() and len(CHARS) == 4

    def hora_dos_bosses(self):
        import bosses                      # importado aqui: bosses usa o hunt
        return self.pode_fazer_bosses() and bosses.esta_na_hora()

    def preparo_completo(self):
        """Armas, conjuntos, compras e imbuements do config.json valem só para o dono dele (chave no config)."""
        return bool(self.cfg.get("hunt", {}).get("preparo_completo"))

    def adicionar_amigo(self, lider, nome):
        if lider.esperar(TEM_AMIGO % json.dumps(nome), timeout=2.0, intervalo=0.2):
            return
        lider.js(ADICIONAR_AMIGO % json.dumps(nome))
        ok = lider.esperar(TEM_AMIGO % json.dumps(nome), timeout=4.0, intervalo=0.2)
        self.log(f"amigos: adicionei {nome}" if ok else f"AVISO: amigos: não consegui adicionar {nome}")

    def vagas_do_hub(self):
        """Funções que têm conta no Hub agora (None fora do Hub)."""
        try:
            dados = json.loads((AQUI / "app_novo" / "contas.json").read_text(encoding="utf-8-sig"))
            nomes = {c["nome"] for c in dados["contas"] if "huntera.com.br" in c["url"]}
        except (OSError, ValueError, KeyError, TypeError):
            return None
        return [c for c in TODOS if c in nomes]

    def acompanhar_contas(self):
        """O dono tirou ou criou uma conta no Hub: o time muda sem desligar o bot."""
        vagas = self.vagas_do_hub()
        if not vagas or not getattr(self, "time_do_bot", None):
            return
        atual = list(CHARS)
        saiu = [c for c in atual if c not in vagas]
        novas = [c for c in vagas if c not in atual]
        if not saiu and (not novas or time.time() - getattr(self, "olhei_contas", 0) < 60):
            return                                  # conta nova ainda sem login: olho de novo em 1 min
        self.olhei_contas = time.time()
        abas = contas()
        equipe = [c for c in vagas if c in abas]
        if not equipe or equipe == atual or any(c in vagas and c not in abas for c in atual):
            return                                  # quem já era do time e sumiu por um instante: espero voltar
        self.abas = abas
        self.time_do_bot = equipe
        CHARS[:] = equipe
        self.estava_cacando = False
        self.log(f"contas mudaram no Hub: time agora é {', '.join(equipe)}")

    def estados(self):
        return juntos(CHARS, lambda c: self.abas[c].js(ESTADO))

    def tentar(self, descricao, funcao, *args):
        """Uma tarefa que falha não derruba o ciclo; vira aviso no log."""
        try:
            return funcao(*args)
        except (Exception, SystemExit) as erro:
            self.log(f"AVISO: {descricao}: {erro}")
            return None

    def destravar(self, motivo, chars=CHARS):
        """Telas que as regras não resolveram: modelo local; sem ele (versão pública), regra fixa."""
        for c in chars:
            r = self.tentar(f"destravar o {c}", ia.destravar if ia else obstaculos.fechar, self.abas[c], motivo)
            if r:
                self.log(f"{c}: {r}")

    # ---------- grupo ----------
    def recarregar(self, chars=CHARS):
        """Depois de sair de uma luta as abas escondidas podem ficar com a tela parada: recarrega e entra de novo."""
        self.log(f"recarregando abas ({', '.join(chars)})...")
        abas = {c: self.abas[c] for c in chars}          # só estas: a conta FARM nunca é tocada
        juntos(abas.values(), lambda p: p.chamar("Page.reload"))
        time.sleep(3)
        fim = time.monotonic() + 35.0
        prontos = set()
        def checar(c):
            p = abas[c]
            self.tentar("entrar no jogo", p.js, JOGAR)
            est = self.tentar(f"estado pós-reload {c}", p.js, ESTADO)
            return bool(est and est.get("stamina") is not None)
        while len(prontos) < len(chars) and time.monotonic() < fim:
            faltando = [c for c in chars if c not in prontos]
            for c, ok in juntos(faltando, checar).items():
                if ok:
                    prontos.add(c)
            if len(prontos) < len(chars):
                time.sleep(0.5)
        self.conectar()

    def formar_party(self):
        """O líder convida o resto do time, que passa a aceitar o que ele propõe; rateio ligado. Sozinho: sem party."""
        if len(CHARS) < 2 or all(e["party"] >= len(CHARS) for e in self.estados().values()):
            return True                                  # o grupo está de pé: não recarrega ninguém
        self.log("montando a party de novo")
        def sair_party(c):
            p = self.abas[c]
            fechar_janelas(p)
            p.js(ABRIR_PARTY)
            if p.esperar("!!document.querySelector('button.party-leave')?.getBoundingClientRect().width", timeout=2.0, intervalo=0.15):
                p.js(SAIR_DA_PARTY)
                p.esperar("!document.querySelectorAll('.party-stamina-row').length", timeout=1.5, intervalo=0.15)
            fechar_janelas(p)
        juntos(CHARS, sair_party)
        ests = self.estados()
        if any(e["party"] > 0 or e["stamina"] is None for e in ests.values()):
            self.recarregar()
        chefe = self.lider()
        lider = self.abas[chefe]
        fechar_janelas(lider)
        for c in self.seguidores():
            topo = self.abas[c].js("(document.querySelector('.header-character-name')?.textContent || '').trim()")
            if isinstance(topo, str) and topo:
                NOMES[c] = topo
            nome = NOMES[c]
            self.adicionar_amigo(lider, nome)
            self.log(f"{chefe}: {nome}: {lider.js(CONVIDAR % json.dumps(nome))}")
            self.abas[c].chamar("Page.bringToFront")
            if not self.abas[c].esperar(ENTRAR_NA_PARTY, timeout=4.0, intervalo=0.2):
                self.log(f"AVISO: {c}: o convite não apareceu")
            self.abas[c].esperar(ACEITAR, timeout=1.5, intervalo=0.2)
            fechar_janelas(self.abas[c])
        lider.chamar("Page.bringToFront")
        fechar_janelas(lider)
        self.aceitar_tudo()
        self.ratear()
        completa = all(e["party"] >= len(CHARS) for e in self.estados().values())
        self.log("party completa" if completa else "AVISO: a party não ficou completa")
        return completa

    # ---------- popups ----------
    def fechar_popups(self):
        def limpar(c):
            p = self.abas[c]
            for _ in range(3):
                r = p.js(SAIR_DA_MORTE)
                if not r:
                    break
                self.log(f"{c}: tela de morte: {r}")
                time.sleep(0.5)
            if p.js(BOTAO % json.dumps("Voltar para o mundo")):     # replay da morte
                self.log(f"{c}: fechei o replay da morte")
            if p.js(BOTAO % json.dumps("Continuar")):
                self.log(f"{c}: fechei o relatório de fim de caçada")
            r = pegar_recompensa(c, p)
            if r != "sem recompensa":
                self.log(f"{c}: recompensa diária: {r}")
        juntos(CHARS, limpar)

    # ---------- Twitch ----------
    def garantir_video(self, c):
        """Reabre o vídeo do canal se estiver fechado. Devolve (aberto, precisei mexer)."""
        mexi = False
        for _ in range(5):
            r = self.abas[c].js(ABRIR_TV)
            if r == "aberto":
                return True, mexi
            if r == "sem botão":
                break
            mexi = True
            time.sleep(3)
        return False, mexi

    def conferir_twitch(self, estados):
        """Na caçada e na cidade: vídeo aberto e os bônus que valem ali (loot e seguidor só caçando)."""
        avisado = self.__dict__.setdefault("twitch_avisado", {})
        for c, e in estados.items():
            aberto, mexi = self.tentar(f"vídeo da Twitch no {c}", self.garantir_video, c) or (False, False)
            if mexi and aberto:
                self.log(f"{c}: vídeo da Twitch reaberto")
                continue                                     # o ícone leva um instante: confere na próxima volta
            esperados = (("loot", "loot"), ("follow", "seguidor"), ("stamina", "stamina"))
            falta = ", ".join(n for k, n in (esperados if e["cacando"] else esperados[2:]) if k not in e["twitch"])
            if not aberto:
                falta = f"{falta} (não consegui abrir o vídeo)" if falta else "(não consegui abrir o vídeo)"
            if falta != avisado.get(c, ""):                  # só quando muda, não a cada volta
                avisado[c] = falta
                self.log(f"AVISO: {c}: falta o bônus da Twitch de {falta}" if falta else f"{c}: bônus da Twitch completos")

    # ---------- cidade ----------
    def guardar_consumiveis(self, c):
        """Anéis e colares ficam na Bolsa; na Mochila eles iriam embora no despacho."""
        p = self.abas[c]
        nomes = {a["nome"] for a in self.cfg["itens"].get(c, [])}
        # Equipamento só se não está vestido nem na Bolsa: cópia repetida é loot, vai no despacho.
        meus = {i["nome"].lower() for i in bolsa(p) + equipados(p)}
        vender = raros.a_vender(self.cfg)        # inclui o que o dono marcou como "não é raro" no painel
        nomes |= set(self.cfg.get("guardar", {}).get(c, [])) - meus
        nomes |= raros.na_bolsa()                # consumíveis que o dono marcou no painel
        self.tentar("ler o que o jogo já vende", raros.aprender_vendas, p, c, self.destinos_vistos, self.log)
        vender = raros.a_vender(self.cfg)
        nomes -= vender
        for movido in guardar(p, nomes):
            self.log(f"{c}: Mochila -> Bolsa: {movido}")
        for movido in guardar(p, set(self.cfg.get("nunca_despachar", [])) - vender):    # drops de boss
            self.log(f"{c}: Mochila -> Bolsa: {movido}")
        sempre = set(self.cfg.get("sempre_depot", [])) - vender
        dp_alvos = {i["nome"]: "Depot" for i in raros.lidos(p) if i["nome"] in sempre or raros.so_serve_para_dp(i)}
        if dp_alvos:
            feitos = raros.marcar_destinos_despacho(p, dp_alvos)
            for nome in sorted(dp_alvos):
                res = feitos.get(nome) or raros.destino_depot(p, nome)
                self.log(f"{c}: {nome} só serve para o DP: {res}")
        for movido in devolver(p, vender):                # para vender
            self.log(f"{c}: Bolsa -> Mochila (vender): {movido}")
        # Dono (20/12): "é raro" no Hub não fazia nada com o que já estava na Bolsa (o despacho só leva a Mochila).
        # Tira da Bolsa o que ele marcou como raro e o separar abaixo marca Depot. Nunca o que é de uso ou favorito.
        raros_dono = {n for n, m in raros.marcas().items() if m in ("raro", "mercado")} | raros.no_depot(self.cfg)
        de_uso = nomes | set(self.cfg.get("guardar", {}).get(c, [])) | {n.lower() for n in raros.favoritos()} \
            | set(self.cfg.get("nunca_despachar", []))
        for movido in devolver(p, raros_dono - de_uso):
            self.log(f"{c}: Bolsa -> Mochila (é raro, vai ao Depot): {movido}")
        vender_alvos = {n: "Vender" for n in ({i["nome"] for i in raros.lidos(p)} & vender)}
        if vender_alvos:
            feitos = raros.marcar_destinos_despacho(p, vender_alvos)
            for nome in sorted(vender_alvos):     # o despacho só leva o que está marcado
                r = feitos.get(nome) or raros.destino_depot(p, nome, "Vender")
                if r != "já era Vender":
                    self.log(f"{c}: {nome}: {r}")
        juntados = juntar(p)
        if juntados:
            self.log(f"{c}: juntei pilhas: {', '.join(juntados)}")
        raros.separar(p, c, nomes | set(self.cfg.get("guardar", {}).get(c, [])), log=self.log)

    def protegidos(self, c):
        """Nomes que nunca podem estar na Mochila na hora do despacho."""
        return ({a["nome"] for a in self.cfg["itens"].get(c, [])} | raros.na_bolsa()
                | (set(self.cfg.get("nunca_despachar", [])) - raros.a_vender(self.cfg)))

    def pode_despachar(self, c):
        """Só vende depois de guardar e conferir: se algo falhar, o loot espera na Mochila."""
        try:
            self.guardar_consumiveis(c)
            p = self.abas[c]
            na_mochila = {i["nome"].lower() for i in mochila(p)}
            # equipamento da lista "guardar" sem outra cópia vestida ou na Bolsa: é a peça em uso, não é loot
            copias = {i["nome"].lower() for i in bolsa(p) + equipados(p)}
            ficaram = sorted(na_mochila & (self.protegidos(c) | (set(self.cfg.get("guardar", {}).get(c, [])) - copias)))
            if "" in na_mochila:
                self.log(f"AVISO: {c}: não despachei, há item na Mochila que não consegui ler")
                return False
        except (Exception, SystemExit) as erro:
            self.log(f"AVISO: {c}: não despachei, falhei ao guardar os itens: {erro}")
            return False
        if ficaram:
            feitos = raros.marcar_destinos_despacho(p, {n: "Depot" for n in ficaram})
            if all(feitos.get(n) in ("Depot marcado", "já era Depot") for n in ficaram):
                self.log(f"{c}: Bolsa cheia; {', '.join(ficaram)} vai para o Depot no despacho")
                return True
            self.log(f"AVISO: {c}: não despachei, ainda na Mochila: {', '.join(ficaram)}. Bolsa cheia?")
            return False
        return True

    def comprar_bless(self, c):
        """Depois de uma morte: compra as 7 de uma vez no Templo."""
        p = self.abas[c]
        estado = None
        for _ in range(30):                              # tela recarregando não é morte: espera voltar
            estado = self.tentar(f"estado do {c}", p.js, ESTADO)
            if estado and (estado["bless"] or estado["na_cidade"]):
                break
            time.sleep(2)
        else:
            self.log(f"AVISO: {c}: a tela não carregou, não li as blessings; confira")
            return
        if bless_completas(estado["bless"]):
            return
        import morte                                     # quem bateu e quanto: guardado antes de seguir
        ficha = self.tentar(f"ficha da morte do {c}", morte.guardar, p, c)
        onde = getattr(self, "boss_atual", None) or self.cfg["hunt"]["local"]
        analise = self.tentar("anotar a morte", morte.anotar, c, onde, ficha)
        if analise and (analise.get("hitkill") or analise.get("sem_utamo")) and onde == self.cfg["hunt"]["local"]:
            if (self.cfg["hunt"].get("escudo_hp") or {}).pop(onde, None):
                import arquivo_seguro
                arquivo_seguro.gravar(AQUI / "config.json", self.cfg)
                self.log(f"SEGURANÇA: morte por hitkill em {onde}; tirei o escudo por HP escolhido pelo dono, volta Magic shield <= 100%")
            if not self.cfg["hunt"].get("risco_hitkill"):
                self.cfg["hunt"]["risco_hitkill"] = True
                import arquivo_seguro
                arquivo_seguro.gravar(AQUI / "config.json", self.cfg)
                self.log(f"SEGURANÇA: {onde} marcado com risco_hitkill (Utamo Vita sempre ativo nos magos)")
        self.log(f"MORTE: {c} em {onde}. Anotado em MORTES.md")
        if not pendencias.gasto_liberado(f"bless:{c}", f"{c} morreu. Comprar as blessings com gold?"):
            self.log(f"AVISO: {c}: sem blessings até o seu OK no Hub")
            return
        fechar_janelas(p)
        p.js("document.querySelector('.hud-city-action.hud-temple').click()")
        time.sleep(2)
        botao = p.js("""(() => { const b = document.querySelector('#blessings-buy-all'); if (!b || b.disabled) return '';
          const t = b.innerText.replace(/\\s+/g, ' ').trim(); b.click(); return t; })()""")
        time.sleep(2)
        confirmou = p.js(BOTAO % json.dumps("Comprar")) or p.js(BOTAO % json.dumps("Confirmar"))
        time.sleep(2)
        p.js("document.querySelector('#blessings-close')?.click()")
        agora = p.js(ESTADO)["bless"]
        self.log(f"{c}: blessings: cliquei em '{botao}'{' e confirmei' if confirmou else ''}, agora {agora}")

    def itens(self, c):
        p = self.abas[c]
        self.guardar_consumiveis(c)
        for alvo in self.cfg["itens"].get(c, []):
            nome, minimo = alvo["nome"], alvo["minimo"]
            lidos = bolsa(p)
            tem = sum(i["qtd"] for i in lidos if i["nome"].lower() == nome)
            pendentes = compras_pendentes()                  # compra que não chegou na Bolsa: não repete
            chave = f"{c}:{nome}"
            if chave in pendentes and (tem > pendentes[chave]["tem"] or time.time() - pendentes[chave]["hora"] > 86400):
                del pendentes[chave]
                gravar_pendentes(pendentes)
            if tem >= minimo:
                continue
            vazio_ate = self.__dict__.setdefault("depot_vazio", {}).get((c, nome), 0)
            if time.time() < vazio_ate:                      # depot já olhado há pouco e sem o item: vai direto à compra
                self.log(f"{c}: {nome}: li {tem} de {minimo}; depot sem o item há pouco, pulo")
            else:
                self.log(f"{c}: {nome}: li {tem} de {minimo}, vendo o depot")
                r = retirar(p, nome)
                self.log(f"{c}: depot: {r}")
                if r.startswith("0 resultados"):
                    self.depot_vazio[(c, nome)] = time.time() + 3600
            fechar_janelas(p)
            time.sleep(1)
            self.guardar_consumiveis(c)
            tem = checklist_motor.quantidade_confirmada(p, nome, minimo - 1)     # leitura baixa errada compraria à toa
            if tem >= minimo:
                continue
            fora = sum(i["qtd"] for i in mochila(p) if i["nome"].lower() == nome)
            if tem + fora >= minimo:       # já tem: comprar repetiria estoque
                self.log(f"AVISO: {c}: {nome}: {fora} na Mochila e {tem} na Bolsa. Passe para a Bolsa.")
                continue
            if not bolsa(p) or any(not i["nome"] for i in bolsa(p)):      # estoque zerado de verdade compra
                # Nome não lido pode ser falha de leitura: comprar aqui repetiria estoque.
                self.log(f"AVISO: {c}: não li a bolsa inteira ({nome}: {tem} de {minimo}), não comprei. Confira.")
                continue
            if chave in pendentes:
                self.log(f"AVISO: {c}: {nome}: já comprei e não chegou na Bolsa; não compro de novo. Confira o depot.")
                continue
            _, gasto, faltam = comprar(p, nome, minimo - tem - fora, None, 3_000_000)
            self.log(f"{c}: {nome}: gastei {gasto}, faltaram {faltam}")
            fechar_janelas(p)
            time.sleep(1)
            self.log(f"{c}: depot: {retirar(p, nome)}")
            fechar_janelas(p)
            self.guardar_consumiveis(c)
            if gasto and sum(i["qtd"] for i in bolsa(p) if i["nome"].lower() == nome) <= tem:
                pendentes[chave] = {"tem": tem, "hora": time.time()}
                gravar_pendentes(pendentes)
                self.log(f"AVISO: {c}: {nome}: comprei e não apareceu na Bolsa; não compro de novo até aparecer")

    def enxugar_bolsa(self, c):
        """O peso atrapalha a caçada: guarda o excedente. Might ring e stone skin (de boss) vêm do depot até o limite."""
        p = self.abas[c]
        manter = {"padrao": 60, "might ring": 100, "stone skin amulet": 50, **self.cfg.get("manter_na_bolsa", {})}
        for nome in ("might ring", "stone skin amulet"):
            tem = sum(i["qtd"] for i in bolsa(p) if i["nome"].lower() == nome)
            vazio_ate = self.__dict__.setdefault("depot_vazio", {}).get((c, nome), 0)
            if tem and tem < manter[nome] and time.time() > vazio_ate:
                r = retirar(p, nome)                     # de graça: nada é comprado aqui
                if r.startswith("0 resultados"):
                    self.depot_vazio[(c, nome)] = time.time() + 3600
                fechar_janelas(p)
                self.guardar_consumiveis(c)
        for feito in guardar_excesso(p, manter):
            self.log(f"{c}: {feito}")

    def vigiar_estoque(self):
        """Na caçada, a cada 10 min: avisa antes de o consumível ou o imbuement acabar. Só lê a tela."""
        arq = AQUI / "conhecimento" / "estoque.json"
        try:
            historico = json.loads(arq.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            historico = {}
        for c in CHARS:
            lidos = bolsa(self.abas[c])
            if lidos and all(i["nome"] for i in lidos):       # leitura pela metade viraria gasto falso
                for alvo in self.cfg["itens"].get(c, []):
                    if alvo["nome"] in checklist_motor.SO_BOSS:     # dono (20/12): might ring só se usa no boss; na caçada não gasta, não avisa
                        continue
                    chave = f"{c}:{alvo['nome']}"
                    qtd = sum(i["qtd"] for i in lidos if i["nome"].lower() == alvo["nome"])
                    vigia.anotar(historico, chave, time.time(), qtd)
                    horas = vigia.horas_restantes(historico[chave])
                    if horas is not None and horas < 1:
                        self.log(f"AVISO: {c}: {alvo['nome']} acaba em cerca de {round(horas * 60)} min ({qtd} na Bolsa)")
            painel = self.abas[c].js(imbuir.PAINEL_IMBUEMENTS) or []
            for nome, horas in vigia.imbuements_acabando(painel, self.plano_imbuements(c)):
                self.log(f"AVISO: {c}: imbuement {nome} acaba em cerca de {round(horas * 60)} min")
        arq.write_text(json.dumps(historico, ensure_ascii=False), encoding="utf-8")

    def vestir_da_caca(self, c):
        """Might ring ou stone skin amulet esquecido depois dos bosses: veste o anel e o colar da caçada (lista itens)."""
        import bosses                                    # importado aqui: bosses usa o hunt
        p = self.abas[c]
        vestidos = inv_motor.nomes_equipados_validos(inv_motor.ler_equipados(p))
        sobra = [n for n in checklist_motor.SO_BOSS if n in vestidos]
        if not sobra:
            return
        na_bolsa = {str(i.get("nome") or "").strip().lower() for i in bolsa(p) if i.get("nome")}
        trocou = []
        for alvo in self.cfg["itens"].get(c, []):
            nome = alvo["nome"]
            if nome in checklist_motor.SO_BOSS or nome == "ring of healing" or nome in vestidos or nome not in na_bolsa:
                continue                                 # ring of healing: o jogo veste sozinho com a mana baixa
            if bosses.equipar(self, c, nome) is not None:
                trocou.append(nome)
        ficou = [n for n in checklist_motor.SO_BOSS if n in inv_motor.nomes_equipados_validos(inv_motor.ler_equipados(p))]
        self.log(f"{c}: tirei acessório de boss da caçada ({', '.join(sobra)}): vesti {', '.join(trocou) or 'nada'}"
                 + (f"; AVISO: continua com {', '.join(ficou)}" if ficou else ""))

    def imbuement_faltando(self, c, arma):
        """Lê no painel do inventário o que de fato está aplicado; só então decide se pode entrar."""
        plano = self.plano_imbuements(c) if self.imbu_ligado(c) else []    # desligado: não imbui nem segura a caçada
        if not plano:
            return []
        painel = self.abas[c].js(imbuir.PAINEL_IMBUEMENTS)
        faltam = imbu_motor.faltando_no_painel(painel, plano, arma,
                                               {linha: nivel for (_, linha), (nivel, _h) in self.detalhe_imbu.get(c, {}).items()})
        # espaço ocupado por outro tipo (ou que a arma não tem): o bot não remove, então não pode travar a caçada
        return None if faltam is None else [l for l in faltam if not imbuir.ainda_ocupado(c, l, painel)]

    def usar_arma_reserva(self, c, arma, sem):
        """Falta crítico e há outra arma igual na Bolsa: escolhe a cópia certa antes de imbuir (dono, 18/12).

        O tempo do imbuement só corre com a arma equipada; uma cópia guardada pode ter horas de Strike.
        Entre as cópias com Strike, veste a de maior tier de forja; se nenhuma tem, imbui a de maior tier.
        A que sai volta para a Bolsa (não é vendida)."""
        if not arma or "Strike" not in sem:
            return sem
        p, nome = self.abas[c], arma.strip().lower()
        bolsa_itens = inv_motor.ler_bolsa_completa(p)
        copias = [(i, inv_motor.tier_e_strike(item.get("nome") or ""))
                  for i, item in enumerate(bolsa_itens)
                  if (item.get("nome") or "").split("\n")[0].strip().lower() == nome]
        if not copias:
            return sem
        vestida = next((inv_motor.tier_e_strike(i.get("nome") or "") for i in inv_motor.ler_equipados_completo(p)
                        if (i.get("nome") or "").split("\n")[0].strip().lower() == nome), (0, 0))
        escolha = inv_motor.escolher_copia(vestida, [x[1] for x in copias])
        if escolha is None:
            self.log(f"{c}: {nome}: a equipada (tier {vestida[0]}) é a melhor para imbuir")
            return sem
        n, (tier, horas) = copias[escolha]
        r = p.js(inv_motor.EQUIPAR_SLOT_BOLSA % n)
        self.log(f"{c}: {nome}: vesti a da Bolsa (tier {tier}, Strike {horas}h) no lugar da equipada (tier {vestida[0]}): {r}")
        time.sleep(1.5)
        for movido in guardar(p, {nome}):                # a que saiu vai para a Mochila: volta para a Bolsa (não vender)
            self.log(f"{c}: Mochila -> Bolsa: {movido}")
        novo = self.imbuement_faltando(c, arma) or []
        novo = [l for l in novo if not imbu_motor.esta_recusado(c, arma, l, imbuir.RECUSADOS)]
        if "Strike" not in novo:
            self.log(f"{c}: a {nome} da Bolsa já tinha crítico: nada comprado")
        return novo

    def plano_imbuements(self, c):
        """A escolha do dono na janela Imbuements (por caçada ou boss); sem escolha, o config.json."""
        tipo, nome = self.alvo_imbu.get(c) or ("cacada", self.cfg["hunt"]["local"])
        escolha = escolha_imbu.do_dono(c, tipo, nome)
        self.detalhe_imbu[c] = {(i["slot"], i["linha"]): (i["nivel"], i["horas"]) for i in escolha or []}
        self.dono_imbu[c] = escolha is not None
        if escolha is not None:
            return [(i["slot"], i["linha"]) for i in escolha]
        por_local = self.cfg["imbuements_por_local"]
        plano = por_local.get(self.cfg["hunt"]["local"])
        if plano is None:                                # local sem plano próprio (ex.: Warzone, dono 21/12): usa o da caçada padrão, não só o crítico
            plano = por_local.get("Grounds of Damnation", {})
        return imbuir.com_critico(plano.get(c, []))

    def imbu_ligado(self, c) -> bool:
        """dono, 21/12: chave por personagem no Hub (sem gold sobrando, não imbui)."""
        try:
            return json.loads((AQUI / "conhecimento" / "imbuements.json").read_text(encoding="utf-8")).get(c, True)
        except (OSError, ValueError):
            return True

    def imbuements(self, c, forcar=False, arma=None):
        if not self.imbu_ligado(c):
            return
        sem = None if forcar else self.imbuement_faltando(c, arma)               # painel já mostra tudo: não reabre a janela de imbuement
        if sem is not None:
            sem = [l for l in sem if not imbu_motor.esta_recusado(c, arma, l, imbuir.RECUSADOS)]
            if not sem:
                return
            sem = self.usar_arma_reserva(c, arma, sem)
            if not sem:
                return
        imbuir.PLANO = self.plano_imbuements(c)
        imbuir.DETALHE, imbuir.DO_DONO = self.detalhe_imbu.get(c, {}), self.dono_imbu.get(c, False)
        if not imbuir.PLANO:
            return
        imbuir.LOG = comprar_mod.LOG = self.log          # o motivo de uma falha fica no registro
        if not imbuir.imbuir(c, self.abas[c], arma=arma):
            self.log(f"AVISO: {c}: imbuement não aplicado, confira")
        self.abas[c].js("document.querySelector('#imbue-close')?.click()")

    def anotar_equipamento(self, c):
        """Para a janela Imbuements do Hub: o que o char usa. Olha a cada 6 h, na cidade."""
        lido = arquivo_seguro.ler(imbuir.EQUIPAMENTOS, {}).get("lido", {}).get(c, 0)
        if time.time() - lido > 6 * 3600:
            imbuir.ler_equipamentos(c, self.abas[c])

    def preco_coin(self):
        p = self.abas[self.lider()]
        p.js("document.querySelector('#nav-store').click()")
        time.sleep(2)
        p.js(CLICAR % (json.dumps("LEILÃO"), '""'))
        time.sleep(2)
        if not p.js(CARTAO_COIN):
            raise RuntimeError("cartão do Huntera Coin não encontrado")
        time.sleep(3)
        numeros = re.findall(r"\b\d{1,3}(?:\.\d{3})+\b", p.js(OFERTA_COIN))
        fechar_janelas(p)
        if not numeros:
            raise RuntimeError("não li o preço do coin")
        preco = int(numeros[-2].replace(".", ""))     # ...preço, total
        with open(AQUI / "precos.csv", "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M')};huntera coin;{preco}\n")
        self.log(f"Huntera Coin: {preco:,}".replace(",", "."))

    def preparar(self):
        """Rotina de cidade. Devolve False se não é seguro entrar na caçada."""
        self.fechar_popups()
        for c in CHARS:
            fechar_janelas(self.abas[c])
            if self.pode_despachar(c):
                self.log(f"{c}: despacho: {despachar(self.abas[c])}")
            time.sleep(1)
        self.tentar("preço do coin", self.preco_coin)
        for c in CHARS:
            if self.parar.is_set():
                return False
            if self.preparo_completo():
                self.tentar(f"itens do {c}", self.itens, c)
                self.tentar(f"excedente do {c}", self.enxugar_bolsa, c)
                self.tentar(f"imbuements do {c}", self.imbuements, c)
                self.tentar(f"equipamento do {c}", self.anotar_equipamento, c)
            fechar_janelas(self.abas[c])
        hoje = time.strftime("%d/%m")
        if getattr(self, "mortes_do_dia", hoje) != hoje:       # "morreu duas vezes" vale por dia
            self.mortes = {}
        self.mortes_do_dia = hoje
        for c, e in self.estados().items():
            bless = e["bless"] or ""
            if not re.match(r"\d+/\d+", bless):                # não li: não é morte; a trava abaixo segura a entrada
                self.log(f"AVISO: {c}: não consegui ler as bless")
                continue
            if not bless_completas(bless):
                self.mortes[c] = self.mortes.get(c, 0) + 1
                self.tentar(f"blessings do {c}", self.comprar_bless, c)
        repetidas = [c for c, n in self.mortes.items() if n >= 2]
        if repetidas:
            self.log(f"PARADO: {', '.join(repetidas)} morreu duas vezes. Treinando; confira antes de voltar a caçar.")
            self.treinar()
            self.parar.wait(10 ** 6)          # o Windows não aceita espera muito maior que isto
            return False
        estados = self.estados()
        sem_bless = [c for c, e in estados.items() if not bless_completas(e["bless"])]
        if sem_bless:
            self.log(f"PARADO: sem as 7 bless: {', '.join(sem_bless)}. Compre e eu continuo.")
            return False
        sem_party = [c for c, e in estados.items() if len(CHARS) > 1 and e["party"] < len(CHARS)]
        if sem_party and not self.tentar("montar a party", self.formar_party):
            self.log(f"PARADO: party incompleta em {', '.join(sem_party)}. Monte o grupo com o {self.lider()} de líder.")
            return False
        return True

    def aplicar_manual(self, c, local):
        """O que o dono escolheu à mão para esta caçada: veste os itens e devolve o nome do conjunto (ou None)."""
        import bosses
        import manual
        escolhido = manual.escolha(local, c)
        for nome in escolhido.get("itens", []):
            self.tentar(f"item escolhido do {c}", bosses.equipar, self, c, nome)
            if not inv_motor.esta_equipado(self.abas[c], nome):
                self.log(f"AVISO: {c}: escolhido à mão {nome}, mas não consegui vestir (está na Bolsa?)")
        return escolhido.get("conjunto")

    def conferir_equipamento(self):
        """Antes da caçada: arma e conjunto de caça nos quatro, relidos na tela. Faltou algo, não entra."""
        import bosses                      # importado aqui: bosses usa o hunt
        import morte
        faltas = []
        if not self.preparo_completo():
            return self.conferir_o_que_tem()
        import perfil
        local = self.cfg["hunt"]["local"]
        do_local = perfil.da_caca(local)
        if not do_local:
            self.tentar(f"ler bestiário de {local}", perfil.detalhar, local)
            prop, faltam = perfil.propor(local, [])
            if prop:
                perfil.salvar(local, prop)
                do_local = perfil.da_caca(local)
                self.log(f"{local}: perfil montado automaticamente pelas fraquezas do bestiário")
            else:
                self.log(f'PARADO: não há perfil para {local} (faltam dados de {", ".join(faltam)})')
                return False
        hist_mortes = {local: morte.protecao_recomendada(local)}
        plano_def = defesa_motor.plano_hunt(local, self.cfg, None, hist_mortes)
        sempre = plano_def.utamo_modo == "shield"

        def conferir_char(c):
            p = self.abas[c]
            fechar_janelas(p)
            arma = do_local["armas"].get(c)
            if c == "EK" and bosses.tipo_arma_ek() != "sword":
                arma = None                                             # as armas anotadas do EK são espadas
            if arma:
                self.tentar(f"arma do {c}", bosses.equipar, self, c, arma)
                if not inv_motor.esta_equipado(p, arma):
                    reserva = bosses.ARMA_PADRAO.get(c)         # sem a arma ideal, a de sempre vale
                    if reserva and reserva != arma and inv_motor.esta_equipado(p, reserva):
                        texto = f"{c}: não tem {arma}. Vou caçar em {local} com {reserva}."
                        if c in ("ED", "MS") and not pendencias.liberado(f"{c}:{arma}:falta", texto):
                            faltas.append(f"{c} sem {arma}: esperando o seu OK no Hub")
                        arma = reserva
                if not inv_motor.esta_equipado(p, arma):
                    faltas.append(f"{c} sem {arma}")
            self.tentar(f"acessórios da caçada do {c}", self.vestir_da_caca, c)
            import manual
            na_mao = next((n for n in manual.escolha(local, c).get("itens", []) if manual.categoria(n) == "Arma"), None)
            if na_mao:                                    # a arma escolhida à mão vale por cima
                arma = na_mao.lower()
            escolhido = self.aplicar_manual(c, local)
            sem = self.imbuement_faltando(c, arma)
            if sem:                                       # a arma/item já recusou: não insiste a cada volta
                sem = [l for l in sem if not imbu_motor.esta_recusado(c, arma, l, imbuir.RECUSADOS)]
            if sem:                                       # agora com a arma certa na mão: tenta uma vez
                with self._imbue_lock:
                    self.tentar(f"imbuements do {c}", self.imbuements, c, True, arma)
                fechar_janelas(p)
                sem = self.imbuement_faltando(c, arma)
                if sem:
                    sem = [l for l in sem if not imbu_motor.esta_recusado(c, arma, l, imbuir.RECUSADOS)]
            if sem is None:
                faltas.append(f"{c}: não li os imbuements")
            elif sem:
                faltas.append(f"{c} sem o imbuement {', '.join(sem)}")
            if c in ("ED", "MS") and arma:                  # varinha sem o espaço escolhido: avisa uma vez e segue com o OK
                recusadas = [l for s, l in self.plano_imbuements(c)
                             if s.startswith("weapon") and imbu_motor.esta_recusado(c, arma, l, imbuir.RECUSADOS)]
                texto = f"{c}: a {arma} não aceitou {', '.join(recusadas)} (sem espaço livre ou não permite)."
                if recusadas and not pendencias.liberado(f"{c}:{arma}:{','.join(recusadas)}", texto):
                    faltas.append(f"{c}: {arma} sem {', '.join(recusadas)}: esperando o seu OK no Hub")
            conjunto = escolhido or do_local["conjuntos"][c]
            if c in ("ED", "MS") and not self.tentar(f"utamo do {c}", bosses.utamo_sempre, self, c, conjunto, sempre,
                                                              False, plano_def.utamo_limite):
                faltas.append(f"{c} com o Magic Shield errado em {conjunto}")
            if not self.tentar(f"conjunto do {c}", bosses.k.usar, p, conjunto):
                faltas.append(f"{c} sem o conjunto {conjunto}")
        juntos(CHARS, conferir_char)
        if faltas:
            self.log(f"PARADO: não entro na caçada: {'; '.join(faltas)}")
        return not faltas

    def conferir_o_que_tem(self):
        """Conta sem a lista do dono: usa o conjunto da caçada se existir no jogo; senão, segue com o que está na barra."""
        import bosses
        import perfil
        local = self.cfg["hunt"]["local"]
        conjuntos = (perfil.da_caca(local) or {}).get("conjuntos") or {"EK": "EK hunt", "RP": "RP hunt"}
        for c in CHARS:
            p = self.abas[c]
            fechar_janelas(p)
            nome = self.aplicar_manual(c, local) or conjuntos.get(c)
            if nome and self.tentar(f"conjunto do {c}", bosses.k.usar, p, nome):
                continue
            aviso = " Confira o Magic Shield (utamo vita) dele." if c in ("ED", "MS") else ""
            self.log(f"AVISO: {c}: sem conjunto da caçada no jogo, uso a barra e a arma atuais.{aviso}")
        return True

    def aceitar_tudo(self):
        def ligar_char(c):
            p = self.abas[c]
            r = p.js(ACEITAR_TUDO)
            if r != "1":
                self.log(f"AVISO: {c}: não liguei o Aceitar tudo do líder ({r or 'continua desligado'})")
            fechar_janelas(p)
        juntos(self.seguidores(), ligar_char)

    def aceitar(self, segundos=8, parar_quando=None):
        """Os três respondem ao que o EK acabou de propor (caçada, sala de boss, rateio)."""
        fim = time.monotonic() + segundos
        while time.monotonic() < fim:
            juntos(self.seguidores(), lambda c: self.abas[c].js(ACEITAR))
            if parar_quando and parar_quando():
                return
            time.sleep(0.25)

    def fotografar(self, estados):
        chars = {}
        for c in CHARS:
            v = self.abas[c].js(r"""(() => ({nivel: (document.body.innerText.match(/LV\s*(\d+)/i) || [])[1] || null,
              exp: (document.body.innerText.match(/(\d+(?:[.,]\d+)?)%/) || [])[1] || null,
              gold: (document.querySelector('.inventory-window')?.innerText.match(/[\d.]{6,}\s*$/) || [''])[0].trim()}))()""")
            chars[c] = {**v, "stamina": estados[c]["stamina"]}
        registro.registrar("caçada", local=self.cfg["hunt"]["local"], chars=chars)

    def alvos(self):
        juntos(CHARS, lambda c: self.tentar(f"aviso patrocinado no {c}", bloquear, self.abas[c]))
        def ajustar_alvo(c):
            querido = "Mais próximo" if c == self.lider() else NOMES[self.lider()]
            if c in getattr(self, "distanciando", ()):       # micro do boss (dono, 21/12): mira o boss; o kite do jogo mantém a distância
                querido = "Boss"
            if getattr(self, "so_boss", False):     # bosses.sem_area: matar os bichos em volta cura o boss
                querido = "Boss"
            antes = self.abas[c].js(ALVO % json.dumps(querido))
            if antes:
                self.log(f"{c}: alvo: {antes} -> {querido}")
        juntos(CHARS, ajustar_alvo)

    def ratear(self):
        if len(CHARS) < 2:
            return
        botao = self.abas[self.lider()].js(LIGAR_RATEIO)
        if botao:
            self.log(f"rateio estava desligado, cliquei em '{botao}'")
            self.aceitar(8)

    # ---------- caçada ----------
    def despachar_juntos(self):
        espera = self.__dict__.get("despacho_espera", {})
        prontos = [c for c in CHARS if time.time() >= espera.get(c, 0)
                   and self.abas[c].js(DESPACHO_PRONTO)]                  # quem está em recarga espera calado
        if not prontos:
            return
        self.log(f"carga alta: despachando {', '.join(prontos)}")
        seguros = [c for c in prontos if self.pode_despachar(c)]
        abertos = [c for c in seguros if self.abas[c].js(DESPACHAR_NA_CACADA)]
        for c in seguros:
            if c not in abertos:
                self.log(f"AVISO: {c}: o botão de despacho sumiu (a caçada acabou?), o loot fica na Mochila")
        time.sleep(2)
        for c in abertos:
            r = self.abas[c].js(CONFIRMAR_DESPACHO)
            self.log(f"{c}: despacho na caçada: {r}")
            if r == "indisponível":          # o botão não avisou da recarga: não insiste por 10 minutos
                self.__dict__.setdefault("despacho_espera", {})[c] = time.time() + 600
            self.abas[c].js("document.querySelector('#quick-sell-close, .quick-sell-cancel')?.click()")

    def flagrante(self, estados):
        """A caçada parou sem o bot mandar: guarda a tela dos quatro antes de fechar qualquer aviso."""
        pasta = AQUI / "conhecimento" / "flagrantes" / time.strftime("%d-%m_%H-%M-%S")
        pasta.mkdir(parents=True, exist_ok=True)
        self.log(f"AVISO: a caçada parou sem o bot mandar; guardando as telas em conhecimento/flagrantes/{pasta.name}")
        for c, p in self.abas.items():
            def guardar_tela(c=c, p=p):
                texto = json.dumps(estados.get(c), ensure_ascii=False) + "\n" + p.js("document.body.innerText")
                (pasta / f"{c}.txt").write_text(texto, encoding="utf-8")
                (pasta / f"{c}.png").write_bytes(p.screenshot())
            self.tentar(f"tela do {c}", guardar_tela)

    # ---------- líder da party ----------
    def lider_da_party(self):
        """Quem é o líder agora: na janela da party os botões de passar a liderança existem em todos, mas só aparecem (têm largura) para o líder."""
        def ver(c):
            p = self.abas[c]
            fechar_janelas(p)
            p.js(ABRIR_PARTY)
            p.esperar("!!document.querySelector('.party-window')?.getBoundingClientRect().width", timeout=2.0, intervalo=0.15)
            eh = bool(p.js("[...document.querySelectorAll('.party-window .party-pass')].some(e => e.getBoundingClientRect().width > 0)"))
            fechar_janelas(p)
            return eh
        lideres = [c for c, eh in juntos(CHARS, ver).items() if eh]
        if len(lideres) == 1:
            return lideres[0]
        padrao = self.lider()
        self.log(f"AVISO: não identifiquei o líder da party ({len(lideres)} candidatos); uso {padrao}")
        return padrao

    def iniciar_cacada(self, local, dificuldade):
        """O líder da party dá a chamada; se a aba dele não conseguir, tenta as outras (só o líder tem o botão)."""
        botoes = ("Iniciar com o time",) if len(CHARS) > 1 else ("Iniciar caçada",)      # sozinho o botão muda de nome
        lider = (len(CHARS) > 1 and self.tentar("líder da party", self.lider_da_party)) or self.lider()
        for c in [lider] + [x for x in CHARS if x != lider]:
            nivel = iniciar(self.abas, local, dificuldade, c, botoes)
            if nivel:
                if c != lider or c != "EK":
                    self.log(f"a chamada da caçada foi dada pelo líder {c}")
                return nivel
        return False

    # ---------- modo bestiário ----------
    def bestiario_aplicar(self, alvo, motivo=""):
        """Põe a caçada do plano no config.json. True se o local mudou."""
        import bestiario_modo as bm
        if not alvo or alvo == self.cfg["hunt"]["local"]:
            return False
        if not bm.definir_local(alvo):
            self.log(f"AVISO: bestiário: não consegui trocar o local para {alvo}")
            return False
        self.cfg = carregar_config()
        self.log(f"bestiário: caçada agora é {alvo}{motivo}")
        return True

    def bestiario_na_cidade(self):
        """Na cidade, antes de entrar: lê o Bestiary, desbloqueia o que está pronto e escolhe a caçada do plano."""
        import bestiario_modo as bm
        if bm.ativo():
            recente = time.time() - getattr(self, "bestiario_hora", 0) < 180 and bm.versao_do_plano() == getattr(self, "bestiario_visto", None)
            if not recente:                              # o preparo pode repetir a volta: não relê o Bestiary a cada 2 min
                self.bestiario_visto = bm.versao_do_plano()
                self.bestiario_hora = time.time()
                self.bestiario_aplicar(bm.escolher(self))
        if not bm.ativo():
            volta = bm.restaurar()                     # desligou ou terminou: o local de antes volta
            if volta:
                self.cfg = carregar_config()
                self.log(f"bestiário: modo desligado, a caçada volta para {volta}")

    def bestiario_vigiar(self):
        """Caçando: a cada 2 min (ou se o dono mexeu no plano) vê se a meta da caçada atual foi batida. True = mandei voltar."""
        import bestiario_modo as bm
        if not bm.ativo():
            if bm.ler_estado().get("original"):          # o dono desligou o modo com o grupo caçando
                volta = bm.restaurar()
                if volta:
                    self.cfg = carregar_config()
                    self.voltar_para_cidade(f"modo bestiário desligado; a caçada volta para {volta}")
                    return True
            return False
        mexeu = bm.versao_do_plano() != getattr(self, "bestiario_visto", None)
        if not mexeu and time.time() - getattr(self, "bestiario_hora", 0) < 120:
            return False
        self.bestiario_visto = bm.versao_do_plano()
        self.bestiario_hora = time.time()
        alvo = bm.escolher(self)
        if alvo and alvo != self.cfg["hunt"]["local"] and self.bestiario_aplicar(alvo):
            self.voltar_para_cidade(f"bestiário: próxima caçada é {alvo}")
            return True
        if alvo is None and not bm.ativo():
            volta = bm.restaurar()
            if volta:
                self.cfg = carregar_config()
                self.voltar_para_cidade(f"modo bestiário concluído; a caçada volta para {volta}")
                return True
        return False

    def voltar_para_cidade(self, motivo):
        self.estava_cacando = False                      # parada pedida não é flagrante
        self.log(f"voltando para a cidade: {motivo}")
        sobrando = sair(self.abas)
        if sobrando:
            self.log(f"AVISO: ainda caçando: {', '.join(sobrando)}")
        time.sleep(5)
        self.fechar_popups()

    def treinar(self):
        for c in CHARS:
            p = self.abas[c]
            fechar_janelas(p)
            if self.pode_despachar(c):
                self.tentar(f"despacho do {c}", despachar, p)
            p.js("document.querySelector('#nav-start-hunt')?.click()")
            time.sleep(2)
            p.js(BOTAO % json.dumps("Treino"))
            time.sleep(2)
            p.js("""(() => { const b = [...document.querySelectorAll('button')].find(
              e => e.innerText.trim() === %s && e.getBoundingClientRect().width); b && b.click(); })()""" % json.dumps(treino_de(c)))
            time.sleep(1)
            ok = p.js(BOTAO % json.dumps("Iniciar treino"))
            self.log(f"{c}: treino de {treino_de(c)}: {'iniciado' if ok else 'NÃO iniciou, confira'}")
            time.sleep(1)
            p.js(BOTAO % json.dumps("Fechar"))

    PEDIDOS = ("treinar.flag", "cancelar_treino.flag", "bosses.flag", "bosses_cacar.flag")

    @property
    def treinando(self):
        """Fica em disco (dono, 21/12): ao reiniciar o bot, quem estava treinando continua até a stamina encher."""
        if "_treinando" not in self.__dict__:
            try:
                d = json.loads((AQUI / "conhecimento" / "treino.json").read_text(encoding="utf-8"))
                self.__dict__["_treinando"] = bool(d.get("treinando")) and time.time() - d.get("quando", 0) < 14 * 3600
            except (OSError, ValueError):
                self.__dict__["_treinando"] = False
        return self.__dict__["_treinando"]

    @treinando.setter
    def treinando(self, valor):
        self.__dict__["_treinando"] = bool(valor)
        try:
            (AQUI / "conhecimento" / "treino.json").write_text(
                json.dumps({"treinando": bool(valor), "quando": time.time()}), encoding="utf-8")
        except OSError:
            pass

    def pedido_de_treino(self, cacando=()):
        """Botões do Hub (dono, 21/12): treinar na cidade, cancelar o treino, checar os bosses agora."""
        pasta = AQUI / "conhecimento"
        cancelar, bosses_agora, treinar = (pasta / n for n in ("cancelar_treino.flag", "bosses.flag", "treinar.flag"))
        bosses_cacar = pasta / "bosses_cacar.flag"
        if not self.pode_fazer_bosses():
            for flag in (bosses_cacar, bosses_agora):
                if flag.exists():
                    flag.unlink(missing_ok=True)
                    self.log("AVISO: bosses desligados: só com os quatro e com a lista de armas do dono")
        if bosses_cacar.exists():                # bosses e depois caçar (o fim da caçada é sempre cidade e treino)
            bosses_cacar.unlink(missing_ok=True)
            import bosses
            self.log("o dono pediu: bosses e depois caçar")
            if cacando:
                self.voltar_para_cidade("o dono pediu os bosses")
            bosses.rodar(self)
            self.treinando = False
            return True
        if cancelar.exists():
            cancelar.unlink(missing_ok=True)
            treinar.unlink(missing_ok=True)
            self.treinando = False
            self.treino_ate = 0
            self.log("o dono cancelou o treino: volto à rotina normal")
            return False                         # segue o passo normal (bosses, checklist, caçada)
        if bosses_agora.exists():
            bosses_agora.unlink(missing_ok=True)
            import bosses
            self.log("o dono pediu para checar os bosses agora")
            if cacando:
                self.voltar_para_cidade("o dono pediu para checar os bosses")
            bosses.rodar(self)
            self.log("bosses feitos: cidade e treino")      # dono, 21/12: o fim de um comando é sempre treinar
            self.treinar()
            self.treinando = True
            return True
        if not treinar.exists():
            return False
        treinar.unlink(missing_ok=True)
        if cacando:
            self.voltar_para_cidade("o dono pediu treino na cidade para recarregar stamina")
        else:
            self.log("o dono pediu treino na cidade para recarregar stamina")
        self.treinar()
        self.treinando = True                    # fica treinando até stamina_cheia_horas, como no treino normal
        return True

    def esperar(self, segundos):
        """Espera, mas acorda na hora se o dono clicar num botão do Hub."""
        fim = time.time() + segundos
        pasta = AQUI / "conhecimento"
        while time.time() < fim and not self.parar.is_set():
            if any((pasta / n).exists() for n in self.PEDIDOS):
                return
            self.parar.wait(min(3, max(0, fim - time.time())))

    def passo(self):
        """Uma olhada nos quatro e a ação correspondente. Devolve quantos segundos esperar."""
        self.acompanhar_contas()
        troca = AQUI / "conhecimento" / "trocar.flag"          # o dono trocou a caçada no aplicativo
        if troca.exists():
            self.cfg = carregar_config()
            if any(e["cacando"] for e in self.estados().values()):
                self.voltar_para_cidade(f"o dono trocou a caçada para {self.cfg['hunt']['local']}")
            troca.unlink()
            return 10
        limites = self.cfg["limites"]
        for c in CHARS:                  # recarregar a página derruba o vigia: religa a cada volta
            self.tentar(f"aviso patrocinado no {c}", bloquear, self.abas[c])
        def no_aplicativo():
            n = bloquear_app()
            if n > self.__dict__.get("avisos_fechados", 0):
                self.log("anúncio do Idle Labs fechado")
            self.avisos_fechados = n
        self.tentar("aviso patrocinado no aplicativo", no_aplicativo)
        transferindo = AQUI / "conhecimento" / "transferindo.flag"   # botão "Transferir gold" do Hub em uso
        if transferindo.exists() and time.time() - transferindo.stat().st_mtime < 600:
            return 15
        estados = self.estados()
        estado_motor = maquina_motor.inferir_estado(estados, treinando=getattr(self, "treinando", False))
        self.tentar("estado para a janela", lambda: (AQUI / "conhecimento" / "estado.json").write_text(
            json.dumps({"hora": time.time(), "estado_motor": estado_motor.value, "chars": estados}, ensure_ascii=False), encoding="utf-8"))
        # queda de conexão: o personagem segue jogando no servidor; não mexer enquanto o cliente reconecta
        caidos = [c for c, e in estados.items() if e.get("reconectando")]
        desde = getattr(self, "caido_desde", None)
        if caidos:
            if not desde:
                self.caido_desde = desde = time.time()
                self.log(f"{', '.join(caidos)}: conexão perdida, o jogo segue; espero reconectar sem mexer")
            if time.time() - desde < LIMITE_RECONEXAO:
                return 20
            self.log(f"AVISO: {', '.join(caidos)} sem reconectar há mais de {LIMITE_RECONEXAO // 60} min; sigo as regras normais")
        elif desde:
            self.log(f"conexão de volta depois de {(time.time() - desde) / 60:.1f} min")
            self.caido_desde = None
        cacando = [c for c, e in estados.items() if e["cacando"]]
        stamina = min((e["stamina"] for e in estados.values() if e["stamina"] is not None), default=None)
        sem_tela = [c for c, e in estados.items() if e["stamina"] is None]
        if sem_tela:                     # carregando ou tela inesperada: não agir nas regras
            self.cegos = getattr(self, "cegos", 0) + 1
            entrando = [c for c in sem_tela if self.abas[c].js(JOGAR)]     # parado na tela de personagem
            if entrando:
                self.log(f"entrando no jogo: {', '.join(entrando)}")
                self.cegos = 0
                return 20
            self.log(f"AVISO: não leio a tela de {', '.join(sem_tela)}")
            if self.cegos >= 2:
                self.destravar("a tela do jogo não aparece", sem_tela)
            return 30
        self.cegos = 0
        self.conferir_twitch(estados)

        if self.pedido_de_treino(cacando):
            return 300 if getattr(self, "treinando", False) else 10

        if getattr(self, "estava_cacando", False) and len(cacando) < len(CHARS):
            self.tentar("flagrante", self.flagrante, estados)
        self.estava_cacando = len(cacando) == len(CHARS)

        if len(cacando) == len(CHARS):
            self.esperou_transicao = 0
            esgotado, horas_sessao = maquina_motor.tempo_sessao_esgotado(getattr(self, "inicio_sessao", time.time()), self.cfg)
            if esgotado:
                self.voltar_para_cidade(f"tempo da sessão concluído ({horas_sessao:.1f}h)")
                self.treinar()
                self.parar.set()
                return 0
            if stamina <= limites["stamina_baixa_horas"]:
                self.voltar_para_cidade(f"stamina em {stamina:.1f}h")
                self.treinar()
                return 300
            carga = max(e["carga"] or 0 for e in estados.values())
            if carga >= limites["despachar_com_carga"]:
                self.despachar_juntos()
            self.ratear()
            self.alvos()
            if time.time() - getattr(self, "foto", 0) >= 600:
                self.foto = time.time()
                self.tentar("diário", self.fotografar, estados)
                faltando_sup = None
                if self.preparo_completo():
                    self.tentar("vigia de estoque", self.vigiar_estoque)
                    faltando_sup = self.tentar("suprimentos críticos", checklist_motor.suprimentos_criticos, self.abas, self.cfg)
                if faltando_sup:
                    self.voltar_para_cidade("suprimento crítico: " + ", ".join(faltando_sup))
                    agora = time.time()
                    self.voltas_sup = [t for t in getattr(self, "voltas_sup", []) if agora - t < 3600] + [agora]
                    if len(self.voltas_sup) >= 3:            # dono (20/12): a madrugada toda voltando para comprar
                        self.voltas_sup = []
                        self.treino_ate = agora + 2 * 3600
                        self.log("PARADO: voltei 3 vezes em 1 h por suprimento; treino por 2 h em vez de gastar gold. Confira o que está acabando.")
                        self.treinar()
                    return 10
                import medidor                       # XP, gold e saldo por hora com a configuração atual
                self.tentar("medição por hora", lambda: self.log(f"medição: {medidor.medir(self)}"))
                import checagem                      # o que está sendo batido serve para o local?
                self.tentar("checagem do local", checagem.conferir, self)
                import banco                         # fichas sempre em dia com o que o bot anotou
                self.tentar("banco de dados", banco.gerar)
            import bosses
            if self.hora_dos_bosses():
                self.voltar_para_cidade("hora dos bosses")
                return 10
            if self.tentar("modo bestiário", self.bestiario_vigiar):
                return 10
            return 30

        if cacando and len(cacando) < len(CHARS):  # tela em transição (recarga do Hub): sem HUD e fora da cidade; dá uma volta de folga
            em_transicao = [c for c, e in estados.items() if c not in cacando and not e["na_cidade"] and e["bless"] is None]
            if em_transicao and getattr(self, "esperou_transicao", 0) < 2:
                self.esperou_transicao = getattr(self, "esperou_transicao", 0) + 1
                self.log(f"{', '.join(em_transicao)}: tela carregando, espero antes de tirar o grupo da caçada")
                return 20
        self.esperou_transicao = 0
        if cacando:                       # alguém morreu ou saiu: todos voltam juntos
            self.voltar_para_cidade(f"só {', '.join(cacando)} continua(m) caçando")
            return 10

        self.fechar_popups()
        import bosses                      # importado aqui: bosses usa o hunt
        if self.hora_dos_bosses():          # bosses vêm antes de tudo: depois treino ou caçada
            self.log("hora dos bosses")
            bosses.rodar(self)
            self.treinando = False
            return 0 if self.parar.is_set() else 10
        esperando = getattr(self, "treinando", False)
        minimo = limites["stamina_cheia_horas"] if esperando or stamina <= limites["stamina_baixa_horas"] else 0
        if stamina < minimo:
            if not esperando:
                self.treinar()
                self.treinando = True
            return 300
        self.treinando = False
        if time.time() < getattr(self, "treino_ate", 0):     # freio de gasto (suprimento ou checklist): treina e espera
            return 300
        if self.pedido_de_treino():
            return 300 if getattr(self, "treinando", False) else 10
        import revisao                     # a cada 10 dias, com todos na cidade: o jogo pode ter mudado
        if revisao.vencida():
            self.tentar("revisão do banco", revisao.rodar, self)
        import bestiario_modo
        plano_antes = bestiario_modo.versao_do_plano()
        self.tentar("modo bestiário", self.bestiario_na_cidade)
        if not checklist_motor.executar_checklist_pre_cacada(self).ok:
            self.falhas_checklist = getattr(self, "falhas_checklist", 0) + 1
            if self.falhas_checklist >= 3:                  # dono (20/12): parado na cidade a madrugada não rende; treina
                self.falhas_checklist = 0
                self.treino_ate = time.time() + 3600
                self.log("PARADO: checklist falhou 3 vezes seguidas; treino por 1 h e tento de novo")
                self.treinar()
            return 120
        self.falhas_checklist = 0
        if self.pedido_de_treino():              # o dono clicou durante o preparo: não entra na caçada
            return 300
        # o preparo leva minutos: se o dono trocou a caçada ou mexeu no modo bestiário nesse meio, começa de novo
        if (AQUI / "conhecimento" / "trocar.flag").exists() or bestiario_modo.versao_do_plano() != plano_antes:
            self.log("a caçada mudou durante o preparo: não entro na antiga")
            return 5
        local = self.cfg["hunt"]["local"]
        nivel = self.iniciar_cacada(local, self.cfg["hunt"]["dificuldade"].capitalize())
        if nivel:
            self.aceitar(14, parar_quando=lambda: all(juntos(CHARS, lambda c: self.abas[c].js("!!document.querySelector('#nav-leave-hunt')")).values()))
            self.alvos()
            self.log(f"caçada iniciada: {local} ({nivel})")
            return 45
        self.log("AVISO: não consegui iniciar a caçada")
        self.destravar("o líder não consegue iniciar a caçada em grupo")
        return 120

    def rodar(self):
        self.inicio_sessao = time.time()
        self.log("bot ligado")
        acordado(True)
        while not self.parar.is_set():                 # jogo ainda fechado ou sem login: tenta até conseguir
            try:
                self.conectar()
                break
            except (Exception, SystemExit) as erro:
                self.log(f"AVISO: NÃO ESTOU LIGADO AO JOGO ({erro}). Confira se os quatro estão logados; tento de novo em 1 min")
                self.parar.wait(60)
        if self.parar.is_set():
            self.log("bot desligado")
            acordado(False)
            return
        while not self.parar.is_set():
            try:
                espera = self.passo()
            except (Exception, SystemExit) as erro:
                self.log(f"ERRO: {erro}")
                espera = 60
                self.tentar("reconectar", self.conectar)
                self.destravar(f"erro no ciclo: {erro}")
            self.esperar(espera)
        self.log("desligando: cidade e treino")
        self.tentar("voltar para a cidade", self.voltar_para_cidade, "bot desligado")
        self.tentar("treino", self.treinar)
        self.log("bot desligado")
        acordado(False)


if __name__ == "__main__":
    bot = Hunt()
    if "--estado" in sys.argv:
        bot.conectar()
        for c, e in bot.estados().items():
            print(c, e)
    else:
        try:
            bot.rodar()
        except KeyboardInterrupt:
            bot.voltar_para_cidade("Ctrl+C")
            bot.treinar()
