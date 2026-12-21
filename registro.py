"""Diário do bot: o que aconteceu em cada boss e caçada, para o especialista aprender com isso.

Uso: python registro.py    (reconstrói os bosses passados a partir do hunt.log)
"""
import json
import re
import time
from pathlib import Path

AQUI = Path(__file__).parent
PASTA = AQUI / "conhecimento"
DIARIO = PASTA / "diario.jsonl"
CHARS = ("EK", "RP", "ED", "MS")


def registrar(tipo, **dados):
    PASTA.mkdir(exist_ok=True)
    dados = {"quando": dados.pop("quando", None) or time.strftime("%d/%m %H:%M"), "tipo": tipo, **dados}
    with open(DIARIO, "a", encoding="utf-8") as f:
        f.write(json.dumps(dados, ensure_ascii=False) + "\n")


def ler():
    try:
        return [json.loads(x) for x in DIARIO.read_text(encoding="utf-8").splitlines() if x.strip()]
    except OSError:
        return []


def importar_log():
    """Cada bloco de linhas de um boss no hunt.log vira uma luta. Refaz só o que veio do log."""
    nomes = json.loads((AQUI / "bosses.json").read_text(encoding="utf-8"))["bosses"]
    linha = re.compile(r"^(\d\d/\d\d) (\d\d:\d\d:\d\d)\s+(.+?): (.*)$")
    lutas, aberta = [], {}
    for texto in (AQUI / "hunt.log").read_text(encoding="utf-8").splitlines():
        m = linha.match(texto)
        if not m or m.group(3) not in nomes:
            continue
        dia, hora, boss, resto = m.groups()
        seg = sum(int(v) * k for v, k in zip(hora.split(":"), (3600, 60, 1)))
        vidas = {c: int(v) for c, v in re.findall(r"(EK|RP|ED|MS) hp(\d+)", resto)}
        fim = re.match(r"(EK|RP|ED|MS): (derrotado|perdido)", resto)
        fuga = resto.startswith(("DESISTI", "saindo", "MORREU"))
        if resto.startswith("armas "):
            aberta[boss] = {"quando": f"{dia} {hora[:5]}", "boss": boss, "armas": resto[6:], "inicio": None,
                            "fim": None, "vida_minima": {}, "resultado": "sem registro"}
            continue
        luta = aberta.get(boss)
        if not luta or not (vidas or fim or fuga or "conjuntos" in resto):
            continue
        luta["inicio"] = luta["inicio"] or seg
        luta["fim"] = seg
        if "conjuntos" in resto and resto.startswith("boss na tela"):
            luta["conjuntos"] = resto.split("conjuntos ", 1)[1]
        for c, v in vidas.items():
            luta["vida_minima"][c] = min(v, luta["vida_minima"].get(c, 100))
        if fuga:
            luta["resultado"] = "morte" if resto.startswith("MORREU") or 0 in vidas.values() else "fuga"
        elif fim and fim.group(2) == "derrotado" and luta["resultado"] == "sem registro":
            luta["resultado"] = "vitória"
        if luta not in lutas:
            lutas.append(luta)
    manter = [r for r in ler() if r.get("origem") != "log"]
    PASTA.mkdir(exist_ok=True)
    DIARIO.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in manter), encoding="utf-8")
    for x in lutas:
        inicio, fim = x.pop("inicio"), x.pop("fim")
        registrar("boss", origem="log", minutos=round((fim - inicio) / 60, 1), **x)
    return len(lutas)


if __name__ == "__main__":
    print("lutas importadas:", importar_log())
