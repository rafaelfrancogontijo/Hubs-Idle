"""Figuras dos itens, animadas como no jogo, a partir dos próprios arquivos de desenho do Huntera.

Não abre janela nem clica em nada: os arquivos são pedidos pela aba do jogo já aberta (como o próprio jogo faz)
e ficam guardados em conhecimento/jogo/. Saída: conhecimento/icones_anim/<nome>.gif (1 quadro se o item não se mexe).

Uso: python figuras_jogo.py                 (todos os itens que o bot conhece)
     python figuras_jogo.py "living armor"  (um ou mais, pelo nome)
"""
import base64
import json
import lzma
import struct
import sys
from pathlib import Path

from painel import icone_de

AQUI = Path(__file__).parent
CACHE = AQUI / "conhecimento" / "jogo"
SAIDA = AQUI / "conhecimento" / "icones_anim"
TAMANHOS = {0: (32, 32), 1: (32, 64), 2: (64, 32), 3: (64, 64)}
FOLHA = 384
PEDIR = """(async u => { const r = await fetch(u); if (!r.ok) return '';
  const b = new Uint8Array(await r.arrayBuffer()); let s = '';
  for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode(...b.subarray(i, i + 32768)); return btoa(s); })(%s)"""


def gif_de(nome):
    return SAIDA / (icone_de(nome).stem + ".gif")


# ---------- arquivos do jogo ----------

_pagina = None


def _aba():
    global _pagina
    if _pagina is None:
        import cdp
        alvos = cdp.listar_paginas(9223) or cdp.listar_paginas()
        if not alvos:
            raise RuntimeError("abra o Hubs Idle (ou o Idle Labs) para eu baixar o desenho")
        _pagina = cdp.Pagina(alvos[-1]["webSocketDebuggerUrl"])
    return _pagina


def arquivo(nome, pasta="/things/1332/"):
    """Conteúdo de um arquivo de desenho do jogo, do cache ou pedido pela aba."""
    caminho = CACHE / nome
    if not caminho.exists():
        texto = _aba().js(PEDIR % json.dumps(pasta + nome))
        dados = base64.b64decode(texto or "")
        if not dados or dados[:9].lower() == b"<!doctype":
            raise RuntimeError(f"o jogo não entregou {nome}")
        CACHE.mkdir(parents=True, exist_ok=True)
        caminho.write_bytes(dados)
    return caminho.read_bytes()


def catalogo():
    return json.loads(arquivo("catalog-content.json").decode("utf-8"))


# ---------- lista de objetos (formato protobuf) ----------

def _varint(b, i):
    n = s = 0
    while True:
        c = b[i]
        i += 1
        n |= (c & 127) << s
        s += 7
        if c < 128:
            return n, i


def campos(b):
    i = 0
    while i < len(b):
        chave, i = _varint(b, i)
        tipo = chave & 7
        if tipo == 0:
            v, i = _varint(b, i)
        elif tipo == 2:
            n, i = _varint(b, i)
            v, i = b[i:i + n], i + n
        elif tipo in (1, 5):
            n = 8 if tipo == 1 else 4
            v, i = b[i:i + n], i + n
        else:
            raise ValueError(f"tipo {tipo} desconhecido")
        yield chave >> 3, v


def desenho_de(aparencia):
    """(ids dos quadros, duração de cada um em ms) de um objeto: só a primeira variação de cada quadro."""
    grupo = next(v for f, v in campos(aparencia) if f == 2)
    info = next(v for f, v in campos(grupo) if f == 3)
    largura = altura = fundo = camadas = 1
    ids, duracoes = [], []
    for f, v in campos(info):
        if f == 1:
            largura = v
        elif f == 2:
            altura = v
        elif f == 3:
            fundo = v
        elif f == 4:
            camadas = v
        elif f == 5:
            if isinstance(v, int):
                ids.append(v)
            else:
                i = 0
                while i < len(v):
                    n, i = _varint(v, i)
                    ids.append(n)
        elif f == 6:
            for g, fase in campos(v):
                if g == 6:
                    d = dict(campos(fase))
                    duracoes.append(d.get(1, 100) or 100)
    passo = largura * altura * fundo * camadas
    fases = max(1, len(duracoes))
    quadros = [ids[p * passo] for p in range(fases) if p * passo < len(ids)]
    return quadros, (duracoes or [100])[:len(quadros)]


def itens_do_jogo():
    """{nome em minúsculas: (quadros, durações)} dos itens. Com nome repetido, fica o que pode ir ao leilão."""
    nome_arquivo = next(c["file"] for c in catalogo() if c["type"] == "appearances")
    saida, com_mercado = {}, set()
    for f, objeto in campos(arquivo(nome_arquivo)):
        if f != 1:
            continue
        d = dict(campos(objeto))
        nome = d.get(4, b"").decode("utf-8", "replace").strip().lower()
        if not nome:
            continue
        mercado = 3 in d and any(g == 36 for g, _ in campos(d[3]))
        if nome in saida and (nome in com_mercado or not mercado):
            continue
        try:
            saida[nome] = desenho_de(objeto)
        except (StopIteration, ValueError, IndexError):
            continue
        if mercado:
            com_mercado.add(nome)
    return saida


# ---------- folhas de figuras ----------

def abrir_folha(bruto):
    """BMP 384x384 compactado -> lista de linhas RGBA, de cima para baixo."""
    i = 0
    while bruto[i] == 0:
        i += 1
    i += 5                                       # marca fixa
    while bruto[i] & 0x80:                       # tamanho compactado
        i += 1
    i += 1
    props, i = bruto[i:i + 5], i + 5 + 8
    d = props[0]
    filtro = {"id": lzma.FILTER_LZMA1, "lc": d % 9, "lp": (d // 9) % 5, "pb": d // 45,
              "dict_size": struct.unpack("<I", props[1:])[0]}
    bmp = lzma.LZMADecompressor(format=lzma.FORMAT_RAW, filters=[filtro]).decompress(bruto[i:])
    inicio, = struct.unpack_from("<I", bmp, 10)
    largura, altura = struct.unpack_from("<ii", bmp, 18)
    linhas = []
    for y in range(abs(altura)):
        base = inicio + y * largura * 4
        linha = bytearray(bmp[base:base + largura * 4])
        linha[0::4], linha[2::4] = linha[2::4], linha[0::4]          # BGRA -> RGBA
        linhas.append(linha)
    return linhas[::-1] if altura > 0 else linhas


_folhas = {}


def sprite(numero, cat):
    """(largura, altura, RGBA) de um quadro."""
    ficha = next(c for c in cat if c["type"] == "sprite" and c["firstspriteid"] <= numero <= c["lastspriteid"])
    if ficha["file"] not in _folhas:
        if len(_folhas) > 40:
            _folhas.clear()
        _folhas[ficha["file"]] = abrir_folha(arquivo(ficha["file"]))
    linhas = _folhas[ficha["file"]]
    larg, alt = TAMANHOS[ficha["spritetype"]]
    pos = numero - ficha["firstspriteid"]
    x, y = (pos % (FOLHA // larg)) * larg, (pos // (FOLHA // larg)) * alt
    return larg, alt, b"".join(bytes(linhas[y + k][x * 4:(x + larg) * 4]) for k in range(alt))


# ---------- GIF ----------

def _lzw(indices):
    limpar, fim = 256, 257
    saida, acumulado, bits = bytearray(), 0, 0

    def emitir(codigo, tamanho):
        nonlocal acumulado, bits
        acumulado |= codigo << bits
        bits += tamanho
        while bits >= 8:
            saida.append(acumulado & 255)
            acumulado >>= 8
            bits -= 8

    tabela, proximo, tamanho = {}, fim + 1, 9
    emitir(limpar, tamanho)
    atual = indices[0]
    for i in indices[1:]:
        chave = (atual, i)
        if chave in tabela:
            atual = tabela[chave]
            continue
        emitir(atual, tamanho)
        tabela[chave] = proximo
        if proximo == (1 << tamanho) and tamanho < 12:
            tamanho += 1
        proximo += 1
        if proximo >= 4095:
            emitir(limpar, tamanho)
            tabela, proximo, tamanho = {}, fim + 1, 9
        atual = i
    emitir(atual, tamanho)
    emitir(fim, tamanho)
    if bits:
        saida.append(acumulado & 255)
    return bytes(saida)


def gif(largura, altura, quadros, duracoes):
    """GIF animado com fundo transparente. quadros = RGBA; magenta ou alfa baixo = transparente."""
    def cor(q, i, corte):
        r, g, b, a = q[i:i + 4]
        if a < 128 or (r, g, b) == (255, 0, 255):
            return None
        return (r >> corte << corte, g >> corte << corte, b >> corte << corte)

    for corte in range(6):
        cores = {cor(q, i, corte) for q in quadros for i in range(0, len(q), 4)} - {None}
        if len(cores) <= 255:
            break
    paleta = sorted(cores)
    indice = {c: n + 1 for n, c in enumerate(paleta)}
    tabela = b"\x00\x00\x00" + b"".join(bytes(c) for c in paleta)
    saida = bytearray(b"GIF89a" + struct.pack("<HHBBB", largura, altura, 0xF7, 0, 0) + tabela.ljust(768, b"\x00"))
    if len(quadros) > 1:
        saida += b"\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"
    for q, ms in zip(quadros, duracoes):
        saida += b"\x21\xf9\x04" + struct.pack("<BHB", 0x09, max(2, round(ms / 10)), 0) + b"\x00"
        saida += b"\x2c" + struct.pack("<HHHHB", 0, 0, largura, altura, 0) + b"\x08"
        dados = _lzw([indice.get(cor(q, i, corte), 0) for i in range(0, len(q), 4)])
        for i in range(0, len(dados), 255):
            parte = dados[i:i + 255]
            saida += bytes([len(parte)]) + parte
        saida += b"\x00"
    return bytes(saida + b"\x3b")


# ---------- o que gerar ----------

def nomes_conhecidos():
    """Itens que aparecem nas telas do Hub: drops, loot dos bosses, inventário e itens do config."""
    nomes = set()
    try:
        for linha in (AQUI / "drops.md").read_text(encoding="utf-8").splitlines():
            col = [c.strip() for c in linha.strip("|").split("|")]
            if len(col) >= 7 and col[1] in ("EK", "RP", "ED", "MS"):
                nomes.add(col[2].lower())
    except OSError:
        pass
    for arq, chave in (("loot_bosses.json", "bosses"), ("equipamentos.json", "chars")):
        try:
            d = json.loads((AQUI / "conhecimento" / arq).read_text(encoding="utf-8"))[chave]
        except (OSError, ValueError, KeyError):
            continue
        for lista in d.values():
            nomes.update(str(i.get("nome", "")).lower() for i in lista)
    try:
        cfg = json.loads((AQUI / "config.json").read_text(encoding="utf-8"))
        nomes.update(n for c, l in cfg.get("guardar", {}).items() if c != "_leia" for n in l)
        nomes.update(i["nome"] for l in cfg.get("itens", {}).values() for i in l)
    except (OSError, ValueError):
        pass
    return {n for n in nomes if n}


def gerar(nomes, refazer=False, avisar=print):
    """Cria o GIF de cada nome que o jogo conhece. Devolve os que ficaram sem figura."""
    faltam = sorted(n for n in {n.lower() for n in nomes} if refazer or not gif_de(n).exists())
    if not faltam:
        return []
    itens, cat, sem = itens_do_jogo(), catalogo(), []
    SAIDA.mkdir(parents=True, exist_ok=True)
    for nome in faltam:
        if nome not in itens:
            sem.append(nome)
            continue
        quadros, duracoes = itens[nome]
        try:
            desenhos = [sprite(q, cat) for q in quadros]
            tmp = gif_de(nome).with_suffix(".tmp")          # o Hub nunca vê um desenho pela metade
            tmp.write_bytes(gif(desenhos[0][0], desenhos[0][1], [d[2] for d in desenhos], duracoes))
            tmp.replace(gif_de(nome))
        except (RuntimeError, StopIteration, OSError, lzma.LZMAError) as erro:
            avisar(f"{nome}: {erro}")
            sem.append(nome)
    return sem


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    pedidos = sys.argv[1:] or sorted(nomes_conhecidos())
    sem = gerar(pedidos, refazer=bool(sys.argv[1:]))
    print(f"{len(pedidos) - len(sem)} figuras prontas em {SAIDA}")
    if sem:
        print("sem figura:", ", ".join(sem))
