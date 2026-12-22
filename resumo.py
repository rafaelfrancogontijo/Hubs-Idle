from __future__ import annotations

from dataclasses import dataclass
import datetime
import io
import json
import os
import re
import statistics
import sys
from typing import Any, Iterable, Sequence

_RE_DIA = re.compile(r"^(\d{2}/\d{2})\s")


@dataclass
class _DadosDia:
    mortes: list[str]
    bosses_vencidos: set[str]
    bosses_perdidos: set[str]
    loot_despachado: int
    gasto_consumiveis: int
    xp_valores: list[float]
    saldo_valores: list[float]
    drops_raros: list[str]


def _coletar_dia(linhas: Iterable[str], dia: str) -> _DadosDia:
    mortes: list[str] = []
    bosses_vencidos: set[str] = set()
    bosses_perdidos: set[str] = set()
    loot_despachado: int = 0
    gasto_consumiveis: int = 0
    xp_valores: list[float] = []
    saldo_valores: list[float] = []
    drops_raros: list[str] = []

    for linha in linhas:
        # Verifica se a linha pertence ao dia solicitado
        if not linha.startswith(f"{dia} "):
            continue
        
        # Extrai a mensagem após o timestamp "dd/mm HH:MM:SS  "
        # O timestamp tem 16 caracteres (dd/mm HH:MM:SS) + 2 espaços = 18
        msg = linha[16:].strip()
        if not msg:
            continue

        # Processamento de Mortes
        if "MORTE:" in msg:
            # Ex: MORTE: ED em Mazoran. Anotado em MORTES.md
            # Extrai o texto entre "MORTE:" e o próximo ponto ou fim da linha
            match = re.search(r"MORTE:\s*(.+?)(?:\.|$)", msg)
            if match:
                mortes.append(match.group(1).strip())

        # Processamento de Bosses Vencidos e Perdidos
        # Formato esperado: <Boss>: <char>: derrotado: itens
        # ou <Boss>: <char>: perdido: ...
        # A linha começa com o nome do boss.
        
        # Verifica se é uma linha de boss (contém "derrotado:" ou "perdido:")
        if "derrotado:" in msg or "perdido:" in msg:
            # O nome do boss é a primeira parte antes do primeiro ":"
            # Ex: "Deathstrike: EK: derrotado: ..." -> Boss: "Deathstrike"
            # Ex: "Gnomevil: EK: perdido: ..." -> Boss: "Gnomevil"
            
            # Encontramos o nome do boss (primeiro token antes de ':')
            boss_match = re.match(r"^([^:]+):", msg)
            if boss_match:
                boss_name = boss_match.group(1).strip()
                
                if "derrotado:" in msg:
                    bosses_vencidos.add(boss_name)
                elif "perdido:" in msg:
                    bosses_perdidos.add(boss_name)

        # Processamento de Loot Despachado
        elif "Despachar por" in msg:
            # Ex: EK: despacho na caçada: Despachar por 1.584.890 gp
            match = re.search(r"por ([\d\.]+) gp", msg)
            if match:
                valor_str = match.group(1).replace(".", "")
                try:
                    loot_despachado += int(valor_str)
                except ValueError:
                    pass

        # Processamento de Gasto em Consumíveis
        elif "gastei " in msg:
            # Ex: EK: sword ring: gastei 105000, faltaram 0
            match = re.search(r"gastei (\d+)", msg)
            if match:
                try:
                    gasto_consumiveis += int(match.group(1))
                except ValueError:
                    pass

        # Processamento de Medições
        elif "medição:" in msg:
            # Ex: medição: 10.1 min: XP 10.4kk/h, saldo 671k/h, dano da party 4584/s
            xp_match = re.search(r"XP ([\d\.]+)kk/h", msg)
            saldo_match = re.search(r"saldo (-?[\d\.]+)k/h", msg)
            if xp_match:
                try:
                    xp_valores.append(float(xp_match.group(1)))
                except ValueError:
                    pass
            if saldo_match:
                try:
                    saldo_valores.append(float(saldo_match.group(1)))
                except ValueError:
                    pass

        # Processamento de Drops Raros
        elif "drop raro:" in msg:
            # Ex: RP: drop raro: energized limb (900.000 gp) -> Depot
            # Formato: <char>: drop raro: <item> ...
            # O personagem é a primeira parte antes de "drop raro:"
            # Ex: "RP: drop raro: ..." -> char: "RP"
            # Ex: "EK: drop raro: ..." -> char: "EK"
            
            # Encontramos o personagem (primeiro token antes de ':')
            char_match = re.match(r"^([^:]+):", msg)
            char_name = ""
            if char_match:
                char_name = char_match.group(1).strip()
            
            # Encontramos o item (após "drop raro:")
            item_match = re.search(r"drop raro:\s*(.+?)(?:\s*->|$)", msg)
            item_name = ""
            if item_match:
                item_name = item_match.group(1).strip()
            
            if char_name and item_name:
                drops_raros.append(f"{char_name}: {item_name}")

    return _DadosDia(
        mortes=mortes,
        bosses_vencidos=bosses_vencidos,
        bosses_perdidos=bosses_perdidos,
        loot_despachado=loot_despachado,
        gasto_consumiveis=gasto_consumiveis,
        xp_valores=xp_valores,
        saldo_valores=saldo_valores,
        drops_raros=drops_raros,
    )


def _formatar_texto(dados: _DadosDia, dia: str) -> str:
    # Construção do texto
    res = [f"Resumo de {dia}"]
    
    # Mortes
    if not dados.mortes:
        res.append("Mortes: 0")
    else:
        m_str = f"Mortes: {len(dados.mortes)}"
        if len(dados.mortes) > 0:
            m_str += " (" + "; ".join(dados.mortes) + ")"
        res.append(m_str)

    # Bosses Vencidos
    if not dados.bosses_vencidos:
        res.append("Bosses vencidos: 0")
    else:
        # Ordenar para consistência, mas o problema não especifica ordem, apenas "nomes sem repetir"
        # Usamos sorted para saída determinística
        vencidos_str = ", ".join(sorted(dados.bosses_vencidos))
        res.append(f"Bosses vencidos: {len(dados.bosses_vencidos)} ({vencidos_str})")

    # Bosses Perdidos
    if not dados.bosses_perdidos:
        res.append("Bosses perdidos: 0")
    else:
        perdidos_str = ", ".join(sorted(dados.bosses_perdidos))
        res.append(f"Bosses perdidos: {len(dados.bosses_perdidos)} ({perdidos_str})")

    # Loot e Gastos
    # Formatar com ponto de milhar
    res.append(f"Loot despachado: {dados.loot_despachado:,} gp".replace(",", "."))
    res.append(f"Gasto em consumíveis: {dados.gasto_consumiveis:,} gp".replace(",", "."))

    # Médias
    if dados.xp_valores:
        media_xp = sum(dados.xp_valores) / len(dados.xp_valores)
        res.append(f"XP média: {media_xp:.1f}kk/h")
    else:
        res.append("XP média: sem medição")

    if dados.saldo_valores:
        media_saldo = sum(dados.saldo_valores) / len(dados.saldo_valores)
        # Se for inteiro, mostrar sem decimal? O exemplo mostra "671k/h" e "-50k/h"
        # Mas "10.4kk/h" tem decimal. Para saldo, o exemplo "671k/h" sugere inteiro.
        # Vamos usar .0f para arredondar para inteiro se for próximo, ou manter 1 decimal?
        # O exemplo "671k/h" é inteiro. "-50k/h" é inteiro.
        # Vamos usar .0f para saldo.
        res.append(f"Saldo médio: {media_saldo:.0f}k/h")
    else:
        res.append("Saldo médio: sem medição")

    # Drops Raros
    if dados.drops_raros:
        res.append(f"Drops raros: {len(dados.drops_raros)}")
        for d in dados.drops_raros:
            res.append(f"  - {d}")
    else:
        res.append("Drops raros: 0")

    return "\n".join(res)


def texto(linhas: Iterable[str], dia: str) -> str:
    return _formatar_texto(_coletar_dia(linhas, dia), dia)


def dias_disponiveis(linhas: Iterable[str]) -> list[str]:
    """Extrai todas as datas 'dd/mm' do hunt.log, da mais recente para a mais antiga sem duplicatas."""
    datas: set[str] = set()
    for linha in linhas:
        match = _RE_DIA.match(linha)
        if match:
            datas.add(match.group(1))
    return sorted(datas, key=lambda d: (int(d[3:5]), int(d[:2])), reverse=True)


DIAS_HISTORICO = 15          # dono (22/12): 15 dias para perceber quem tenta manipular o mercado
FORA_DO_NORMAL = 0.30        # quanto o preço do dia pode se afastar do normal antes de avisar


def _data_do_dia(dia: str, hoje: datetime.date) -> datetime.date | None:
    """'dd/mm' vira data (o ano é o de hoje; se cair no futuro, o anterior)."""
    try:
        d = datetime.date(hoje.year, int(dia[3:5]), int(dia[:2]))
    except ValueError:
        return None
    return d if d <= hoje else d.replace(year=hoje.year - 1)


def _janela(linhas_csv: Iterable[str], fim: datetime.date) -> list[str]:
    inicio = (fim - datetime.timedelta(days=DIAS_HISTORICO - 1)).isoformat()
    return [l for l in linhas_csv if inicio <= l.strip()[:10] <= fim.isoformat()]


def historico_por_dia(linhas_csv: Iterable[str]) -> dict[str, list[tuple[str, int]]]:
    """{item: [(aaaa-mm-dd, preço do meio daquele dia)]}, do mais antigo para o mais novo."""
    vistos: dict[str, dict[str, list[int]]] = {}
    for linha in linhas_csv:
        partes = linha.strip().split(";")
        if len(partes) != 3 or not partes[2].strip().isdigit():
            continue
        vistos.setdefault(partes[1].strip().lower(), {}).setdefault(partes[0].strip()[:10], []).append(int(partes[2]))
    return {item: [(d, round(statistics.median(v))) for d, v in sorted(dias.items())] for item, dias in vistos.items()}


def mercado_do_dia(linhas_csv: Iterable[str], dia: str, hoje: datetime.date | None = None) -> list[dict[str, Any]]:
    """O mercado visto naquele dia: só o que se sabia até ali, nos últimos 15 dias.
    "normal" é o meio dos preços dos dias anteriores: um dia manipulado quase não mexe nele."""
    fim = _data_do_dia(dia, hoje or datetime.date.today())
    if fim is None:
        return []
    linhas = _janela(linhas_csv, fim)
    dias, itens = historico_por_dia(linhas), resumo_mercado(linhas)
    for i in itens:
        serie = dias[i["item"]]
        anteriores = [p for _, p in serie[:-1]]
        i["normal"] = round(statistics.median(anteriores)) if anteriores else 0
        i["fora"] = len(anteriores) >= 3 and abs(i["ultimo"] - i["normal"]) > i["normal"] * FORA_DO_NORMAL
        i["historico"] = [{"dia": f"{d[8:10]}/{d[5:7]}", "preco": p} for d, p in serie]
    return itens


def resumo_mercado(linhas_csv: Iterable[str]) -> list[dict[str, Any]]:
    """Agrupa preços de precos.csv por item e ordena com 'huntera coin' primeiro."""
    grupos: dict[str, dict[str, Any]] = {}
    for linha in linhas_csv:
        linha = linha.strip()
        if not linha:
            continue
        partes = linha.split(";")
        if len(partes) != 3:
            continue
        quando_raw, item_raw, preco_raw = partes
        quando = quando_raw.strip()
        item = item_raw.strip().lower()
        if not quando or not item:
            continue
        try:
            preco = int(preco_raw.strip())
        except ValueError:
            continue
        registro = grupos.get(item)
        if registro is None:
            grupos[item] = {
                "item": item,
                "ultimo": preco,
                "min": preco,
                "max": preco,
                "soma": preco,
                "amostras": 1,
                "quando": quando,
            }
        else:
            registro["min"] = min(registro["min"], preco)
            registro["max"] = max(registro["max"], preco)
            registro["soma"] += preco
            registro["amostras"] += 1
            if quando >= registro["quando"]:
                registro["ultimo"] = preco
                registro["quando"] = quando

    resultado: list[dict[str, Any]] = []
    for registro in grupos.values():
        resultado.append({
            "item": registro["item"],
            "ultimo": registro["ultimo"],
            "min": registro["min"],
            "max": registro["max"],
            "media": round(registro["soma"] / registro["amostras"]),
            "amostras": registro["amostras"],
            "quando": registro["quando"],
        })
    resultado.sort(key=lambda d: (0 if d["item"] == "huntera coin" else 1, str(d["item"])))
    return resultado


def painel_dados(linhas: Sequence[str], dia: str, linhas_csv: Iterable[str] = ()) -> dict[str, Any]:
    """Consolida métricas do dia, texto de resumo e resumo de mercado para o painel."""
    dias = dias_disponiveis(linhas)
    if dia not in dias:
        dias.insert(0, dia)
    dados = _coletar_dia(linhas, dia)
    xp_kk_h = round(sum(dados.xp_valores) / len(dados.xp_valores), 2) if dados.xp_valores else 0.0
    saldo_k_h = round(sum(dados.saldo_valores) / len(dados.saldo_valores)) if dados.saldo_valores else 0
    return {
        "dia": dia,
        "dias": dias,
        "loot_gp": dados.loot_despachado,
        "gasto_gp": dados.gasto_consumiveis,
        "lucro_gp": dados.loot_despachado - dados.gasto_consumiveis,
        "xp_kk_h": xp_kk_h,
        "saldo_k_h": saldo_k_h,
        "mortes": len(dados.mortes),
        "bosses_vencidos": len(dados.bosses_vencidos),
        "drops_raros": len(dados.drops_raros),
        "texto": _formatar_texto(dados, dia),
        "mercado": mercado_do_dia(linhas_csv, dia),
    }


if __name__ == "__main__":
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")

    args = sys.argv[1:]
    modo_painel = "--painel" in args
    if modo_painel:
        idx = args.index("--painel")
        if idx + 1 < len(args) and not args[idx + 1].startswith("-"):
            data_alvo = args[idx + 1]
        else:
            outros = [a for a in args if a != "--painel" and not a.startswith("-")]
            data_alvo = outros[0] if outros else datetime.datetime.now().strftime("%d/%m")
    elif args:
        data_alvo = args[0]
    else:
        data_alvo = datetime.datetime.now().strftime("%d/%m")

    # Lê o arquivo hunt.log na mesma pasta do módulo
    # Usamos os.path para garantir que esteja na pasta do módulo
    script_dir = os.path.dirname(os.path.abspath(__file__))
    log_path = os.path.join(script_dir, "hunt.log")

    try:
        if modo_painel:
            linhas: list[str] = []
            if os.path.exists(log_path):
                with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                    linhas = f.readlines()
            csv_path = os.path.join(script_dir, "precos.csv")
            linhas_csv: list[str] = []
            if os.path.exists(csv_path):
                with open(csv_path, "r", encoding="utf-8", errors="replace") as f_csv:
                    linhas_csv = f_csv.readlines()
            print(json.dumps(painel_dados(linhas, data_alvo, linhas_csv), ensure_ascii=False))
        else:
            with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                linhas = f.readlines()

            resultado = texto(linhas, data_alvo)
            print(resultado)
    except FileNotFoundError:
        print("Erro: Arquivo hunt.log não encontrado.")
    except Exception as e:
        print(f"Erro ao processar: {e}")
