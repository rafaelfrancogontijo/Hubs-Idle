"""As decisões do dono que o Hub deixa mudar (janela "Ajustes do bot"). Tudo fica no config.json.

Uso (o Hub chama):  python ajustes.py listar            -> conhecimento/ajustes_tela.json
                    python ajustes.py gravar <arquivo>  -> {chave: valor}; valor null = voltar ao padrão
"""
import copy
import json
import sys
from pathlib import Path

import arquivo_seguro

AQUI = Path(__file__).parent
CONFIG = AQUI / "config.json"
TELA = AQUI / "conhecimento" / "ajustes_tela.json"
CHARS = ("EK", "RP", "ED", "MS")
JA, RELIGAR = False, True


def _n(chave, grupo, rotulo, ajuda, padrao, minimo, maximo, religar=RELIGAR, inteiro=True):
    return {"chave": chave, "grupo": grupo, "tipo": "numero", "rotulo": rotulo, "ajuda": ajuda, "padrao": padrao,
            "min": minimo, "max": maximo, "inteiro": inteiro, "religar": religar}


def _o(chave, grupo, rotulo, ajuda, tipo, padrao, religar=JA):
    return {"chave": chave, "grupo": grupo, "tipo": tipo, "rotulo": rotulo, "ajuda": ajuda, "padrao": padrao, "religar": religar}


ESQUEMA = [
    _o("hunt.risco_hitkill", "Caçada", "Magic Shield sempre ligado nos magos", "Desligado: na caçada comum o escudo só entra com a vida em 90% ou menos.", "sim", True),
    _o("hunt.escudo_hp", "Caçada", "Vida para ligar o escudo, por caçada", "Uma por linha: Nome da caçada = 75. Vale por cima da opção de cima. Uma morte ali apaga a linha.", "mapa", {}),
    _n("limites.despachar_com_carga", "Caçada", "Despachar com a carga em", "0,80 = 80% da capacidade.", 0.8, 0.3, 0.98, JA, False),
    _n("limites.stamina_baixa_horas", "Caçada", "Parar para treinar com a stamina em (horas)", "0,34 = 20 minutos.", 0.34, 0.1, 10, JA, False),
    _n("limites.stamina_cheia_horas", "Caçada", "Voltar a caçar com a stamina em (horas)", "", 11.9, 1, 12, JA, False),
    _n("limites.repor_na_cacada_minimo", "Caçada", "Na caçada, voltar para repor quando sobrar", "Quantidade de consumível.", 2, 0, 100, JA),

    _o("bosses_pular", "Bosses", "Nunca fazer", "Um boss por linha. A janela Bosses também marca isso.", "lista", []),
    _o("bosses_dano_alto", "Bosses", "Perigosos (vestem proteção antes)", "Um por linha.", "lista", []),
    _o("bosses_por_ultimo", "Bosses", "Deixar para o fim da fila", "Um por linha, na ordem.", "lista", ["Jaul"]),
    _o("bosses_sem_fraqueza", "Bosses", "Entrar mesmo sem fraqueza anotada", "Um por linha.", "lista", []),
    _n("ajustes.max_mortes_no_dia", "Bosses", "Mortes em boss que encerram o dia", "", 2, 1, 5),
    _n("ajustes.morte_minima", "Bosses", "Usar SD só se o boss recebe de Morte pelo menos (%)", "", 75, 0, 150),
    _n("ajustes.gelo_minimo", "Bosses", "EK larga a winterblade se o gelo render menos que (%)", "", 90, 0, 150),
    _n("ajustes.empate_elementos", "Bosses", "Usar os dois elementos se a diferença for até (pontos)", "", 5, 0, 50),
    _o("micro_boss.ligado", "Bosses", "Magos se afastam quando o boss encosta", "Ainda não provado num boss de verdade.", "sim", False),
    _n("micro_boss.queda_pct", "Bosses", "Afastar quando a vida cair (pontos)", "", 12, 3, 60, JA),

    _o("imbuements.protecoes_ignoradas", "Imbuements e compras", "Proteções que o bot nunca compra", "Ex.: Dragon Hide (uma por linha). Não vale para o que você escolher na janela Imbuements.", "lista", []),
    _n("imbuements.teto_imbuement_protecao", "Imbuements e compras", "Teto de um imbuement de proteção (gold)", "", 1000000, 0, 10000000, JA),
    _n("imbuements.teto_material_protecao", "Imbuements e compras", "Teto de material de proteção (gold)", "", 500000, 0, 10000000, JA),
    _n("ajustes.teto_por_material", "Imbuements e compras", "Teto por material dos outros imbuements (gold)", "Trava contra oferta fora da curva.", 2000000, 100000, 20000000),
    _o("itens", "Imbuements e compras", "Mínimo de consumíveis", "Uma por linha: nome = quantidade. Se faltar, o bot completa (depot primeiro, depois compra com gold).", "minimos", {}),

    _n("ajustes.valor_raro", "Loot", "Equipamento da caçada vai ao depot a partir de (gold)", "Valor no leilão.", 500000, 0, 100000000),
    _n("ajustes.janela_raros_horas", "Loot", "Janela de itens raros mostra as últimas (horas)", "", 24, 1, 240),
    _o("vender", "Loot", "Sempre vender na loja", "Um item por linha.", "lista", []),
    _o("sempre_depot", "Loot", "Sempre guardar no depot", "Um item por linha.", "lista", []),
    _o("nunca_despachar", "Loot", "Nunca entra no despacho", "Um item por linha.", "lista", []),
    _o("guardar", "Loot", "Fica na Bolsa de cada personagem", "Um item por linha.", "por_char", {}),

    _n("ajustes.reconexao_minutos", "Programa", "Esperar o jogo reconectar (minutos) antes de agir", "", 15, 1, 120),
    _o("hunt.preparo_completo", "Programa", "O bot compra, imbui e faz boss", "Desligado: só caça com o que já está vestido.", "sim", True),
]
POR_CHAVE = {e["chave"]: e for e in ESQUEMA}


def _pegar(cfg, chave, padrao=None):
    for parte in chave.split("."):
        if not isinstance(cfg, dict) or parte not in cfg:
            return padrao
        cfg = cfg[parte]
    return cfg


def numero(nome, padrao):
    """Para os valores que antes eram fixos no código: config.json -> ajustes.<nome>."""
    v = _pegar(arquivo_seguro.ler(CONFIG, {}), f"ajustes.{nome}", padrao)
    e = POR_CHAVE.get(f"ajustes.{nome}")
    ok = isinstance(v, (int, float)) and not isinstance(v, bool) and (not e or e["min"] <= v <= e["max"])
    return v if ok else padrao


def valor_na_tela(cfg, e):
    v = _pegar(cfg, e["chave"], e["padrao"])
    if e["tipo"] == "minimos":
        return {c: {i["nome"]: i["minimo"] for i in v.get(c, [])} for c in CHARS}
    if e["tipo"] == "por_char":
        return {c: v.get(c, []) for c in CHARS}
    return v


def validar(e, v):
    """Mensagem de erro em português, ou "" se o valor serve."""
    t = e["tipo"]
    if t == "numero":
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not e["min"] <= v <= e["max"]:
            return f"{e['rotulo']}: use um número de {e['min']} a {e['max']}"
        if e["inteiro"] and v != int(v):
            return f"{e['rotulo']}: use um número inteiro"
    elif t == "sim" and not isinstance(v, bool):
        return f"{e['rotulo']}: sim ou não"
    elif t == "lista" and not (isinstance(v, list) and all(isinstance(x, str) for x in v)):
        return f"{e['rotulo']}: uma linha por nome"
    elif t == "mapa" and not (isinstance(v, dict) and all(isinstance(x, (int, float)) and 1 <= x <= 100 for x in v.values())):
        return f"{e['rotulo']}: cada linha é Nome = número de 1 a 100"
    elif t == "minimos" and not (isinstance(v, dict) and all(isinstance(q, int) and 0 <= q <= 1000 for d in v.values() for q in d.values())):
        return f"{e['rotulo']}: cada linha é nome = quantidade (0 a 1000)"
    elif t == "por_char" and not (isinstance(v, dict) and all(isinstance(x, str) for d in v.values() for x in d)):
        return f"{e['rotulo']}: uma linha por item"
    return ""


def aplicar(cfg, mudancas):
    """(novo config, erros). valor None volta ao padrão. Com qualquer erro, nada muda."""
    novo, erros = copy.deepcopy(cfg), []
    for chave, v in mudancas.items():
        e = POR_CHAVE.get(chave)
        if not e:
            erros.append(f"ajuste desconhecido: {chave}")
            continue
        if v is None:
            if e["tipo"] in ("minimos", "por_char"):
                continue                                  # são a lista do dono: não há padrão para voltar
            v = copy.deepcopy(e["padrao"])
        erro = validar(e, v)
        if erro:
            erros.append(erro)
            continue
        if e["tipo"] == "numero" and e["inteiro"]:
            v = int(v)
        *caminho, ultimo = chave.split(".")
        alvo = novo
        for parte in caminho:
            alvo = alvo.setdefault(parte, {})
        if e["tipo"] == "minimos":
            alvo[ultimo] = {**alvo.get(ultimo, {}), **{c: [{"nome": n, "minimo": q} for n, q in d.items()] for c, d in v.items()}}
        elif e["tipo"] == "por_char":
            alvo[ultimo] = {**alvo.get(ultimo, {}), **v}
        else:
            alvo[ultimo] = v
    return (cfg if erros else novo), erros


def listar():
    cfg = arquivo_seguro.ler(CONFIG, {})
    TELA.parent.mkdir(exist_ok=True)
    TELA.write_text(json.dumps([{**e, "valor": valor_na_tela(cfg, e)} for e in ESQUEMA], ensure_ascii=False), encoding="utf-8")


def gravar(mudancas):
    with arquivo_seguro.travado(CONFIG):
        cfg = arquivo_seguro.ler(CONFIG, None)
        if not isinstance(cfg, dict):
            return ["não consegui ler o config.json"]
        novo, erros = aplicar(cfg, mudancas)
        if not erros:
            arquivo_seguro.gravar(CONFIG, novo)
    return erros


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["gravar"]:
        erros = gravar(json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")))
        if erros:
            sys.exit("\n".join(erros))
    listar()
