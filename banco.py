"""Banco de conhecimento em fichas pequenas, para o Claude e a IA local lerem só o necessário.

Uso: python banco.py                   (refaz as fichas a partir dos arquivos do bot)
     python banco.py buscar ed gelo    (mostra só as fichas que tratam disso)
     python banco.py indice            (uma linha por ficha)

As fichas são GERADAS: não editar à mão (a próxima geração sobrescreve). O que for anotação livre vai em
banco/notas/, que o gerador não toca.
"""
import ast
import json
import re
import sys
import unicodedata
from pathlib import Path

AQUI = Path(__file__).parent
BANCO = AQUI / "banco"
CHARS = {"EK": "Personagem EK (Elite Knight)", "RP": "Personagem RP (Royal Paladin)", "ED": "Personagem ED (Elder Druid)",
         "MS": "Personagem MS (Master Sorcerer)"}


def ler(nome):
    try:
        return (AQUI / nome).read_text(encoding="utf-8-sig")
    except OSError:
        return ""


def dados(nome):
    try:
        return json.loads(ler(nome))
    except ValueError:
        return {}


def apelido(texto):
    sem = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", sem).strip("-")[:50]


def ficha(pasta, nome, titulo, linhas):
    corpo = "\n".join(linhas).strip()
    if not corpo:
        return
    destino = BANCO / pasta / f"{apelido(nome)}.md"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(f"# {titulo}\n{corpo}\n", encoding="utf-8")


def secoes(arquivo):
    """(título, linhas) de cada bloco '##' ou '###' de um .md."""
    titulo, linhas = "Início", []
    for linha in ler(arquivo).splitlines():
        m = re.match(r"^#{1,3} (.+)", linha)
        if m:
            if any(x.strip() for x in linhas):
                yield titulo, linhas
            titulo, linhas = m.group(1), []
        else:
            linhas.append(linha)
    if any(x.strip() for x in linhas):
        yield titulo, linhas


def documentos():
    for arquivo, pasta in (("CLAUDE.md", "regra"), ("REGRAS.md", "regra-aprendida"), ("MANUAL.md", "manual"),
                           ("CONTINUAR.md", "andamento"), ("PENDENTE.md", "pendente"), ("BOSSES.md", "boss-regra"),
                           ("MELHORIAS.md", "melhoria")):
        for titulo, linhas in secoes(arquivo):
            ficha(pasta, titulo, f"{titulo} ({arquivo})", linhas)
    erros = [l for l in ler("ERROS.md").splitlines() if re.match(r"\|\s*\d+\s*\|", l)]
    for l in erros:
        n, erro, causa, trava = ([c.strip() for c in l.strip("|").split("|")] + [""] * 4)[:4]
        ficha("erro", f"{int(n):02d}-{erro}", f"Erro {n}", [f"Erro: {erro}", f"Causa: {causa}", f"Trava: {trava}"])
    for titulo, linhas in secoes("ERROS.md"):
        if "trava" in titulo.lower():
            ficha("erro", "sem-trava", titulo, linhas)


def monstros_e_bosses():
    banco = dados("bosses.json")
    tabela = banco.get("monstros", {})
    onde = {}
    for grupo in ("bosses", "locais"):
        for nome, lista in banco.get(grupo, {}).items():
            for m in lista:
                if not m.startswith("mapa de "):
                    onde.setdefault(m, []).append(nome)

    def media(lista):
        lidos = [tabela[m] for m in lista if tabela.get(m)]
        return {k: round(sum(r.get(k, 100) for r in lidos) / len(lidos)) for k in lidos[0]} if lidos else {}

    def frase(r):
        return ", ".join(f"{k} {v}%" for k, v in sorted(r.items(), key=lambda x: -x[1]))

    for m in sorted(set(tabela) | set(onde)):
        r = tabela.get(m)
        ficha("monstro", m, f"Monstro {m}",
              [f"Recebe: {frase(r)}" if r else "Resistências: NÃO ANOTADAS (ler no Bestiary; nunca tratar como neutro)",
               f"Aparece em: {', '.join(onde.get(m, [])) or '—'}"])
    resultados = [l for l in ler("hunt.log").splitlines() if re.search(r"MORREU|derrotado|bosses interrompidos", l)]
    for grupo, pasta, rotulo in (("bosses", "boss", "Boss"), ("locais", "local", "Local de caça")):
        for nome, lista in banco.get(grupo, {}).items():
            med = media(lista)
            falta = [m for m in lista if not tabela.get(m) and not m.startswith("mapa de ")]
            vivos = {k: v for k, v in med.items() if k in ("Fogo", "Energia", "Gelo", "Terra", "Sagrado", "Morte")}
            ficha(pasta, nome, f"{rotulo} {nome}",
                  [f"Monstros: {', '.join(lista) or 'NÃO LIDOS'}",
                   f"Média do que recebem: {frase(med)}" if med else "Sem resistências anotadas",
                   f"Melhor elemento: {max(vivos, key=vivos.get)}; pior: {min(vivos, key=vivos.get)}" if vivos else "",
                   f"Sem resistência anotada: {', '.join(falta)}" if falta else "",
                   *([f"Último registro: {l}" for l in resultados if f"{nome}:" in l or f"no {nome}" in l][-2:])])


def armas_e_perks():
    """Uma ficha por arma que os chars já usaram: elemento medido ou lido, level e os talentos de cada nível."""
    elementos = dados("conhecimento/armas.json")
    for c, lidas in dados("conhecimento/proficiencia.json").items():
        for nome, a in lidas.items():
            texto = a.get("perks", "")
            level = re.search(r"arma de level (\d+)", texto)
            linhas = [f"Usada por: {c}. {a['rotulo']}. Level do item: {level.group(1) if level else '?'}.",
                      f"Elemento: {elementos.get(nome, 'não confirmado')}", "Talentos (ativar custa gold):"]
            for n, corpo in re.findall(r"Level (\d) [\d.]+ exp (.*?)(?=Level \d [\d.]+ exp|Os perks só valem|$)", texto):
                corpo = re.sub(r"^(Liberado|Bloqueado|Bônus escolhido) ", r"(\1) ", corpo)
                linhas.append(f"- nível {n} " + re.sub(r" Ativar: [\d.]+ gold", ";", corpo).strip())
            ficha("arma", nome, f"Arma {nome}", linhas)


def personagens():
    cfg, conjuntos, boss = dados("config.json"), dados("conjuntos.json"), dados("bosses_config.json")
    bolsas, skills, armas = dados("bolsas.json"), dados("skills.json"), dados("conhecimento/armas.json")
    padrao = dict(re.findall(r'"(\w\w)": "([^"]+)"', (re.search(r"ARMA_PADRAO = (\{.*?\})", ler("bosses.py")) or [""])[0]))
    for c, nome in CHARS.items():
        mortes = sorted((AQUI / "conhecimento" / "mortes").glob(f"*_{c}.txt"))
        imb = cfg.get("imbuements_por_local", {}).get(cfg.get("hunt", {}).get("local"), {}).get(c, [])
        ficha("char", c, f"{c} {nome}",
              [f"Arma padrão da caçada: {padrao.get(c, 'arco (não trocar)')}"
               + (f" ({armas[padrao[c]]})" if padrao.get(c) in armas else " (elemento não confirmado)" if c in padrao else ""),
               f"Consumíveis mínimos: {', '.join(f'{i['nome']} {i['minimo']}' for i in cfg.get('itens', {}).get(c, []))}",
               f"Imbuements no local: {', '.join(f'{t} em {s}' for s, t in imb) or 'nenhum'}",
               f"Fica na Bolsa: {', '.join(cfg.get('guardar', {}).get(c, []))}",
               f"Mortes anotadas: {', '.join(p.name for p in mortes) or 'nenhuma'}"])
        for conjunto, acoes in conjuntos.get(c, {}).items():
            limpas = [a for a in acoes if a != "Definir ação"]
            ficha(f"conjunto/{c.lower()}", conjunto, f"Conjunto '{conjunto}' do {c}", ["Ações: " + ", ".join(limpas)])
        for conjunto, acoes in boss.get("conjuntos", {}).get(c, {}).items():
            ficha(f"conjunto/{c.lower()}", conjunto, f"Conjunto de boss '{conjunto}' do {c}", ["Ações: " + ", ".join(acoes)])
        ficha("bolsa", c, f"Bolsa do {c} (última foto)",
              [", ".join(f"{i['nome']} x{i.get('qtd', 1)}" for i in bolsas.get(c, []))])
        linhas, vistos = [], set()
        for item in skills.get(c, {}).get("grade", {}).values():
            n, t = item.get("nome", ""), re.sub(r"\s+", " ", item.get("detalhe", ""))
            if not n or n in vistos:
                continue
            vistos.add(n)
            t = t[len(n):].strip() if t.startswith(n) else t
            linhas.append(f"- **{n}**: {t[:230]}")
        ficha("magia", c, f"Ações do {c} (texto lido no jogo)", linhas)
    ficha("arma", "elementos", "Elemento das armas (só o confirmado)",
          [f"- {a}: {e}" for a, e in armas.items()] + ["Arma fora desta lista: elemento NÃO confirmado."])


def historico():
    log = ler("hunt.log").splitlines()
    vendas = {}
    for l in log:
        m = re.match(r"(\d\d/\d\d) .*?(EK|RP|ED|MS): despacho.*?por ([\d.]+) gp", l)
        if m:
            chave = (m.group(1), m.group(2))
            vendas[chave] = vendas.get(chave, 0) + int(m.group(3).replace(".", ""))
    ficha("historico", "vendas", "Loot vendido por dia e char",
          [f"- {d} {c}: {v:,} gp".replace(",", ".") for (d, c), v in sorted(vendas.items())])
    diario = [json.loads(l) for l in ler("conhecimento/diario.jsonl").splitlines() if l.strip()]
    ficha("historico", "diario", "Últimas fotos da caçada (nível, exp, gold, stamina)",
          [json.dumps(r, ensure_ascii=False) for r in diario[-6:]])
    import medidor
    ficha("historico", "medicoes", "XP, gold, gasto e saldo por hora em cada configuração de caçada", medidor.resumo())
    ficha("historico", "drops", "Drops guardados", ler("drops.md").splitlines())
    ficha("historico", "precos", "Preços vistos no mercado", ler("precos.csv").splitlines()[-30:])
    ficha("historico", "checagem", "Última checagem automática", ler("conhecimento/checagem.json").splitlines())
    for p in sorted((AQUI / "conhecimento" / "mortes").glob("*.txt")):
        t = p.read_text(encoding="utf-8").split("Os Golpes que Acertaram")[0]
        ficha("morte", p.stem, f"Ficha de morte {p.stem}", [re.sub(r"\n\s*\n", "\n", t)])


def codigo():
    """Mapa do código: o que cada arquivo faz e em que linha está cada função."""
    for p in sorted(AQUI.glob("*.py")):
        try:
            arvore = ast.parse(p.read_text(encoding="utf-8-sig"))
        except SyntaxError:
            continue
        linhas = [(ast.get_docstring(arvore) or "(sem descrição)").strip(), ""]
        for no in arvore.body:
            nos = [no] + (list(no.body) if isinstance(no, ast.ClassDef) else [])
            for f in nos:
                if isinstance(f, (ast.FunctionDef, ast.ClassDef)):
                    d = (ast.get_docstring(f) or "").split("\n")[0]
                    linhas.append(f"- {f.name} (linha {f.lineno}){': ' + d if d else ''}")
        ficha("codigo", p.stem, f"Código {p.name}", linhas)


def fichas():
    return sorted(BANCO.rglob("*.md")) if BANCO.exists() else []


def indice():
    linhas = []
    for p in fichas():
        if p.name == "INDICE.md":
            continue
        primeira = p.read_text(encoding="utf-8").split("\n", 1)[0].lstrip("# ")
        linhas.append(f"- {p.relative_to(BANCO).as_posix()}: {primeira}")
    return "\n".join(linhas)


def gerar():
    for passo in (documentos, monstros_e_bosses, armas_e_perks, personagens, historico, codigo):
        passo()
    BANCO.mkdir(exist_ok=True)
    (BANCO / "INDICE.md").write_text("# Índice do banco\nBuscar: `python banco.py buscar <palavras>`\n\n" + indice() + "\n",
                                     encoding="utf-8")
    return len(fichas()) - 1


VAZIAS = {"o", "a", "os", "as", "de", "do", "da", "no", "na", "em", "um", "uma", "que", "qual", "com", "para", "e",
          "por", "se", "ele", "ela", "como", "porque", "usa", "usar", "esta", "foi"}


def buscar(consulta, limite=6000):
    """As fichas que mais tratam das palavras pedidas, inteiras, até o limite de letras."""
    palavras = [w for w in apelido(consulta).split("-") if len(w) > 1 and w not in VAZIAS]
    if not fichas():
        gerar()
    notas = []
    for p in fichas():
        if p.name == "INDICE.md":
            continue
        texto = p.read_text(encoding="utf-8")
        titulo = "-" + apelido(p.relative_to(BANCO).as_posix()[:-3] + " " + texto.split("\n", 1)[0]) + "-"
        corpo = "-" + "-".join(apelido(l) for l in texto.splitlines()) + "-"
        achadas = [w for w in palavras if f"-{w}-" in titulo or f"-{w}-" in corpo]
        if not achadas:
            continue
        pontos = sum(10 * (f"-{w}-" in titulo) + min(corpo.count(f"-{w}-"), 3) for w in achadas)
        if p.parent.name in ("codigo", "bolsa"):        # só quando perguntam por eles
            pontos -= 8
        notas.append((len(achadas), pontos - len(texto) / 1500, texto))
    saida, usado = [], 0
    for _, _, texto in sorted(notas, key=lambda x: (x[0], x[1]), reverse=True):
        if usado + len(texto) > limite:
            continue
        saida.append(texto)
        usado += len(texto)
    return "\n".join(saida)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["buscar"]:
        print(buscar(" ".join(sys.argv[2:])) or "nada no banco sobre isso")
    elif sys.argv[1:2] == ["indice"]:
        print(indice())
    else:
        print(f"{gerar()} fichas em {BANCO}")
