"""Visual do bot: transforma o hunt.log em frases, mostra os quatro e o loot precioso. Não toca no jogo."""
import json
import re
import time
import tkinter as tk
from pathlib import Path

AQUI = Path(__file__).parent
LOG, DROPS, ICONES = AQUI / "hunt.log", AQUI / "drops.md", AQUI / "conhecimento" / "icones"

FUNDO, PAINEL, BORDA = "#12141c", "#1b1e29", "#2b3040"
TEXTO, FRACO = "#e8e6df", "#8b8fa3"
OURO, VERDE, LARANJA, VERMELHO, AZUL = "#e8b85a", "#6fd08c", "#f0994a", "#ef6a6a", "#72b7ff"
CHARS = {"EK": ("Personagem EK", "Knight", "#e2574c"), "RP": ("Personagem RP", "Paladin", "#e8b85a"),
         "ED": ("Personagem ED", "Druid", "#5fc27e"), "MS": ("Personagem MS", "Sorcerer", "#8f7bea")}
LINHA = re.compile(r"^(\d\d/\d\d) (\d\d:\d\d):\d\d\s+(.*)$")


def icone_de(nome):
    return ICONES / (re.sub(r"[^a-z0-9]+", "_", nome.lower()).strip("_") + ".png")


def ler_json(nome):
    try:
        return json.loads((AQUI / "conhecimento" / nome).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def ultima_medicao():
    try:
        return json.loads((AQUI / "conhecimento" / "medicoes.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    except (OSError, ValueError, IndexError):
        return {}


def vendido_hoje():
    try:
        texto = LOG.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 0
    hoje = time.strftime("%d/%m")
    return sum(int(v.replace(".", "")) for v in re.findall(rf"(?m)^{hoje} .*despacho.*?por ([\d.]+) gp", texto))


def curto(n):
    if abs(n) >= 1e6 or 1e3 <= abs(n) < 1e4:
        milhao = abs(n) >= 1e6
        return f"{n / (1e6 if milhao else 1e3):.1f}".replace(".", ",") + ("kk" if milhao else "k")
    return f"{n / 1e3:.0f}k" if abs(n) >= 1e3 else str(round(n))


def traduzir(msg):
    """(símbolo, cor, char, frase) ou None quando a linha é só ruído."""
    char = ""
    m = re.match(r"^(EK|RP|ED|MS): (.*)$", msg)
    if m:
        char, msg = m.groups()
    boss = ""
    m = re.match(r"^([A-Z][\w' -]+?): (.*)$", msg)
    if m and not char and m.group(1) not in ("AVISO", "ERRO", "PARADO"):
        boss, msg = m.groups()
        m2 = re.match(r"^(EK|RP|ED|MS): (.*)$", msg)
        if m2:
            char, msg = m2.groups()

    if re.search(r"juntei pilhas|conjunto '.*' salvo|Bosstiary|hp\d+ mp\d+|sem recompensa$", msg) and "derrotado" not in msg:
        return None
    if msg.startswith("medição:") or re.search(r"bônus da Twitch ativos", msg):
        return None                                  # os números ficam no resumo; o aviso velho da Twitch repetia
    if "MORREU" in msg:
        return "✖", VERMELHO, char, f"{boss}: {msg.replace('MORREU', 'morreu')}"
    if msg.startswith(("ERRO", "PARADO")):
        return "✖", VERMELHO, char, msg
    if "drop raro" in msg:
        return "★", OURO, char, "Drop raro: " + msg.split("drop raro: ", 1)[1].split(" -> ")[0]
    if "derrotado" in msg:
        return "⚔", VERDE, "", f"{boss} derrotado"
    if msg.startswith(("DESISTI", "saindo")):
        return "⚠", LARANJA, char, f"{boss}: saímos da luta, vida baixa"
    if msg.startswith("armas "):
        return "⚔", AZUL, "", f"Preparando {boss}"
    if msg.startswith("boss na tela"):
        return "⚔", OURO, "", f"{boss} apareceu"
    if msg.startswith("no caminho"):
        return "➤", FRACO, "", f"A caminho de {boss}"
    if msg.startswith("pulei"):
        return "·", FRACO, "", f"{boss}: {msg}"
    m = re.search(r"despacho.*?por ([\d.]+) gp", msg)
    if m:
        return "$", OURO, char, f"Vendeu o loot por {m.group(1)} gp"
    if msg.startswith("Mochila -> Bolsa: "):
        return "▣", FRACO, char, "Guardou " + msg.split(": ", 1)[1]
    m = re.match(r"equipar (.+): ok", msg)
    if m:
        return "◆", FRACO, char, f"Equipou {m.group(1)}"
    if msg.startswith("alvo: "):
        return "➤", FRACO, char, "Alvo ajustado para " + msg.split("-> ")[1]
    if msg.startswith("rateio"):
        return "·", FRACO, "", "Rateio ligado"
    if msg.startswith("blessings"):
        return "✚", AZUL, char, "Comprou as blessings"
    if msg.startswith("caçada iniciada"):
        return "⚔", VERDE, "", "Caçada iniciada: " + msg.split(": ", 1)[1]
    if msg.startswith("treino"):
        return "◆", AZUL, char, msg.capitalize()
    if "AVISO" in msg or "não" in msg:
        texto = msg.replace("AVISO: ", "")
        return "⚠", LARANJA, char, (f"{boss}: {texto}" if boss else texto)[:130]
    return "·", TEXTO, char, (f"{boss}: {msg}" if boss else msg)[:130]


def ler_drops():
    try:
        linhas = DROPS.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    campos = ("quando", "char", "nome", "qtd", "valor", "origem", "destino")
    return [dict(zip(campos, (c.strip() for c in l.strip("|").split("|"))))
            for l in linhas if re.match(r"\| \d\d/\d\d", l)]


class Painel:
    def __init__(self, janela):
        self.janela = janela
        janela.title("Huntera Bot")
        janela.geometry("980x740")
        janela.minsize(820, 620)
        janela.configure(bg=FUNDO)
        self.posicao = 0
        self.ultima = ""
        self.vida = {}
        self.imagens = []
        self.drops_vistos = None

        topo = tk.Frame(janela, bg=FUNDO)
        topo.pack(fill="x", padx=16, pady=(14, 8))
        tk.Label(topo, text="HUNTERA BOT", bg=FUNDO, fg=OURO, font=("Segoe UI", 18, "bold")).pack(side="left")
        self.estado = tk.Label(topo, text="● aguardando", bg=PAINEL, fg=FRACO, font=("Segoe UI", 10, "bold"), padx=14, pady=6)
        self.estado.pack(side="right")

        cartoes = tk.Frame(janela, bg=FUNDO)
        cartoes.pack(fill="x", padx=10)
        self.cartoes = {}
        for i, (c, (nome, classe, cor)) in enumerate(CHARS.items()):
            f = tk.Frame(cartoes, bg=PAINEL, highlightbackground=BORDA, highlightthickness=1)
            f.grid(row=0, column=i, padx=6, sticky="nsew")
            cartoes.columnconfigure(i, weight=1, uniform="c")
            tk.Frame(f, bg=cor, height=3).pack(fill="x")
            tk.Label(f, text=nome, bg=PAINEL, fg=TEXTO, font=("Segoe UI", 11, "bold"), anchor="w").pack(fill="x", padx=10, pady=(6, 0))
            tk.Label(f, text=classe, bg=PAINEL, fg=cor, font=("Segoe UI", 8), anchor="w").pack(fill="x", padx=10)
            barra = tk.Canvas(f, height=8, bg=BORDA, highlightthickness=0)
            barra.pack(fill="x", padx=10, pady=(4, 2))
            vida = tk.Label(f, text="vida —", bg=PAINEL, fg=FRACO, font=("Segoe UI", 8), anchor="w")
            vida.pack(fill="x", padx=10)
            nota = tk.Label(f, text="", bg=PAINEL, fg=FRACO, font=("Segoe UI", 8), anchor="nw", justify="left", height=2, wraplength=200)
            nota.pack(fill="x", padx=10, pady=(2, 8))
            self.cartoes[c] = (barra, vida, nota)

        resumo = tk.Frame(janela, bg=FUNDO)
        resumo.pack(fill="x", padx=10, pady=(10, 0))
        self.numeros = {}
        for i, (chave, rotulo, cor) in enumerate((("xp", "XP por hora", VERDE), ("saldo", "Saldo por hora (RP)", OURO),
                                                  ("dano", "Dano da party por segundo", AZUL),
                                                  ("vendido", "Loot vendido hoje", OURO))):
            f = tk.Frame(resumo, bg=PAINEL, highlightbackground=BORDA, highlightthickness=1)
            f.grid(row=0, column=i, padx=6, sticky="nsew")
            resumo.columnconfigure(i, weight=1, uniform="r")
            valor = tk.Label(f, text="—", bg=PAINEL, fg=cor, font=("Segoe UI", 15, "bold"))
            valor.pack(pady=(6, 0))
            tk.Label(f, text=rotulo, bg=PAINEL, fg=FRACO, font=("Segoe UI", 8)).pack(pady=(0, 6))
            self.numeros[chave] = valor

        abas = tk.Frame(janela, bg=FUNDO)
        abas.pack(fill="x", padx=16, pady=(12, 0))
        self.botoes = {}
        for chave, rotulo in (("atividade", "Atividade"), ("loot", "★ Loot precioso")):
            b = tk.Button(abas, text=rotulo, relief="flat", bd=0, padx=16, pady=6, font=("Segoe UI", 10, "bold"),
                          activebackground=BORDA, activeforeground=TEXTO, command=lambda k=chave: self.abrir(k))
            b.pack(side="left", padx=(0, 4))
            self.botoes[chave] = b

        self.rodape = tk.Frame(janela, bg=FUNDO)
        self.rodape.pack(side="bottom", fill="x", padx=16, pady=(0, 12))
        corpo = tk.Frame(janela, bg=PAINEL, highlightbackground=BORDA, highlightthickness=1)
        corpo.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        self.texto = tk.Text(corpo, bg=PAINEL, fg=TEXTO, relief="flat", wrap="word", font=("Segoe UI", 10),
                             padx=14, pady=10, state="disabled", spacing1=3, spacing3=3, cursor="arrow")
        self.texto.tag_config("hora", foreground=FRACO, font=("Consolas", 9))
        for c, (_, _, cor) in CHARS.items():
            self.texto.tag_config(c, foreground=cor, font=("Segoe UI", 9, "bold"))
        for cor in (TEXTO, FRACO, OURO, VERDE, LARANJA, VERMELHO, AZUL):
            self.texto.tag_config(cor, foreground=cor)

        self.loot = tk.Canvas(corpo, bg=PAINEL, highlightthickness=0)
        self.grade = tk.Frame(self.loot, bg=PAINEL)
        janela_interna = self.loot.create_window(0, 0, window=self.grade, anchor="nw")
        self.grade.bind("<Configure>", lambda e: self.loot.configure(scrollregion=self.loot.bbox("all")))
        self.loot.bind("<Configure>", lambda e: self.loot.itemconfigure(janela_interna, width=e.width))
        janela.bind_all("<MouseWheel>", lambda e: self.aba == "loot" and self.loot.yview_scroll(-e.delta // 120, "units"))
        self.abrir("atividade")
        self.atualizar()

    def abrir(self, aba):
        self.aba = aba
        for chave, b in self.botoes.items():
            b.configure(bg=PAINEL if chave == aba else FUNDO, fg=OURO if chave == aba else FRACO)
        (self.loot if aba == "atividade" else self.texto).pack_forget()
        (self.texto if aba == "atividade" else self.loot).pack(fill="both", expand=True)

    def atualizar(self):
        try:
            self.ler_log()
            self.ao_vivo()
            self.mostrar_loot()
        except (OSError, tk.TclError, KeyError, TypeError):
            pass
        self.janela.after(1500, self.atualizar)

    def ler_log(self):
        if not LOG.exists():
            return
        with open(LOG, "rb") as f:
            f.seek(0, 2)
            fim = f.tell()
            f.seek(self.posicao or max(0, fim - 30000))
            dados = f.read()
        corte = dados.rfind(b"\n") + 1
        self.posicao = f_pos = (self.posicao or max(0, fim - 30000)) + corte
        if not corte:
            return
        novas = dados[:corte].decode("utf-8", "replace").splitlines()
        # segue o fim: decidido antes do lote (a janela ainda sem tamanho fazia a lista parar no meio)
        no_fim = self.ultima == "" or self.texto.yview()[1] > 0.95
        for linha in novas:
            self.linha(linha)
        if no_fim:
            self.janela.after(200, lambda: self.texto.see("end"))

    def linha(self, linha):
        m = LINHA.match(linha)
        if not m:
            return
        dia, hora, msg = m.groups()
        for c, hp in re.findall(r"(EK|RP|ED|MS) hp(\d+)", msg):
            self.barra(c, int(hp))
        self.status(msg)
        if msg == "bot ligado":                      # recado de antes do reinício não vale mais
            for cartao in self.cartoes.values():
                cartao[2].configure(text="")
        t = traduzir(msg)
        if not t:
            return
        simbolo, cor, char, frase = t
        if char:
            self.cartoes[char][2].configure(text=f"{hora}  {frase}"[:70])
        if frase == self.ultima:
            return
        self.ultima = frase
        self.texto.configure(state="normal")
        self.texto.insert("end", f"{hora}  ", "hora")
        self.texto.insert("end", f"{simbolo}  ", cor)
        if char:
            self.texto.insert("end", f"{char}  ", char)
        self.texto.insert("end", frase + "\n", cor if cor != FRACO else FRACO)
        self.texto.configure(state="disabled")

    def barra(self, c, hp):
        cor = VERDE if hp >= 60 else LARANJA if hp >= 35 else VERMELHO
        self.encher(c, hp / 100, cor, f"vida {hp}% (boss)")

    def encher(self, c, parte, cor, legenda):
        barra, texto, _ = self.cartoes[c]
        barra.update_idletasks()
        barra.delete("all")
        barra.create_rectangle(0, 0, barra.winfo_width() * min(1, parte), 8, fill=cor, width=0)
        texto.configure(text=legenda)

    def ao_vivo(self):
        """Situação e stamina de cada um (do bot) e os números da última medição."""
        estado, medida = ler_json("estado.json"), ultima_medicao()
        armas = (ler_json("medidor_ultima.json").get("contexto") or {}).get("armas", {})
        chars = estado.get("chars", {}) if time.time() - estado.get("hora", 0) < 180 else {}
        if chars and not str(self.estado.cget("text")).startswith(("● boss", "● deslig")):
            cacando = sum(1 for e in chars.values() if e.get("cacando"))
            texto, cor = (("● caçando", VERDE) if cacando == len(chars) else ("● na cidade", AZUL) if not cacando
                          else (f"● {cacando} de {len(chars)} caçando", LARANJA))
            self.estado.configure(text=texto, fg=cor)
            for c, e in chars.items():
                h = e.get("stamina")
                if c in self.cartoes and h is not None:
                    cor = VERDE if h >= 6 else LARANJA if h >= 1 else VERMELHO
                    arma = armas.get(c, "")
                    self.encher(c, h / 12, cor, f"stamina {int(h)}:{int(h % 1 * 60):02d}"
                                + (f"  ·  {arma}" if arma and arma != "?" else ""))
        if medida:
            self.numeros["xp"].configure(text=curto(medida["xp_h"]))
            self.numeros["saldo"].configure(text=curto(medida["saldo_h"]))
            self.numeros["dano"].configure(text=curto(sum(medida.get("dps", {}).values())))
        self.numeros["vendido"].configure(text=curto(vendido_hoje()))

    def status(self, msg):
        m = re.match(r"^([A-Z][\w' -]+?): (armas|boss na tela|no caminho)", msg)
        if m:
            texto, cor = f"● boss: {m.group(1)}", OURO
        elif msg.startswith(("caçada iniciada", "carga em")):
            texto, cor = "● caçando", VERDE
        elif "treino de" in msg:
            texto, cor = "● treinando", AZUL
        elif msg.startswith("desligando"):
            texto, cor = "● desligando", LARANJA
        elif msg == "bot desligado":
            texto, cor = "● desligado", FRACO
        elif msg.startswith(("bosses: fim", "bot ligado")):
            texto, cor = "● na cidade", AZUL
        else:
            return
        self.estado.configure(text=texto, fg=cor)

    def mostrar_loot(self):
        drops = ler_drops()
        chave = (len(drops), len(list(ICONES.glob("*.png"))) if ICONES.exists() else 0)
        if chave == self.drops_vistos:
            return
        self.drops_vistos = chave
        for w in self.grade.winfo_children():
            w.destroy()
        self.imagens = []
        total = sum(int(d["valor"].replace(".", "")) for d in drops if d["valor"].replace(".", "").isdigit())
        tk.Label(self.grade, text=f"{len(drops)} itens guardados  ·  valor no leilão somado: {total:,} gp".replace(",", "."),
                 bg=PAINEL, fg=OURO, font=("Segoe UI", 11, "bold"), anchor="w").grid(row=0, column=0, columnspan=3, sticky="w", padx=14, pady=10)
        for i in range(3):
            self.grade.columnconfigure(i, weight=1, uniform="l")
        for i, d in enumerate(reversed(drops)):
            f = tk.Frame(self.grade, bg=FUNDO, highlightbackground=BORDA, highlightthickness=1)
            f.grid(row=1 + i // 3, column=i % 3, padx=8, pady=6, sticky="nsew")
            quadro = tk.Canvas(f, width=68, height=68, bg=BORDA, highlightthickness=0)
            quadro.pack(side="left", padx=10, pady=10)
            caminho = icone_de(d["nome"])
            if caminho.exists():
                img = tk.PhotoImage(file=str(caminho))
                vezes = max(1, 64 // max(img.width(), img.height(), 1))
                img = img.zoom(vezes) if vezes > 1 else img
                self.imagens.append(img)
                quadro.create_image(34, 34, image=img)
            else:
                quadro.create_text(34, 34, text="★", fill=OURO, font=("Segoe UI", 22))
            dados = tk.Frame(f, bg=FUNDO)
            dados.pack(side="left", fill="both", expand=True, pady=8)
            cor = CHARS.get(d["char"], ("", "", FRACO))[2]
            tk.Label(dados, text=d["nome"][:1].upper() + d["nome"][1:], bg=FUNDO, fg=TEXTO, font=("Segoe UI", 10, "bold"), anchor="w",
                     wraplength=180, justify="left").pack(fill="x")
            preco = f"{d['valor']} gp" if d["valor"] not in ("?", "1") else "sem preço"
            tk.Label(dados, text=preco, bg=FUNDO, fg=OURO, font=("Segoe UI", 9), anchor="w").pack(fill="x")
            tk.Label(dados, text=f"{d['char']}  ·  {d['quando']}", bg=FUNDO, fg=cor, font=("Segoe UI", 8), anchor="w").pack(fill="x")
            tk.Label(dados, text=d["destino"], bg=FUNDO, fg=FRACO, font=("Segoe UI", 8), anchor="w").pack(fill="x")
