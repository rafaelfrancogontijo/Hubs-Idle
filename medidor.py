"""Mede XP, gold, gasto, saldo e dano por hora na caçada, lendo o Analisador de caçada (premium).

Lê de qualquer char que tenha o analisador liberado e aberto (hoje só o RP). XP, gold, gasto e saldo são os
DELE; o dano é o da party. Só lê: não zera a sessão nem muda nada (no máximo o "‹" para voltar à lista).
Cada trecho entre duas leituras vira uma linha em conhecimento/medicoes.jsonl, com as armas e conjuntos
usados. Trecho em que algo mudou no meio é descartado, para não misturar uma configuração com outra.
Uso: python medidor.py          (mede agora, compara com a leitura anterior e mostra o resumo)
     python medidor.py resumo
"""
from __future__ import annotations

import io
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

from cdp import Pagina
import conjunto
from itens import equipados

PASTA = Path(__file__).parent / "conhecimento"
MEDICOES = PASTA / "medicoes.jsonl"
ULTIMA = PASTA / "medidor_ultima.json"
NOMES = {"EK": "Personagem EK", "RP": "Personagem RP", "ED": "Personagem ED", "MS": "Personagem MS"}
CURTOS = {"XP ganha": "xp", "Gold": "gold", "Gasto": "gasto", "Saldo": "saldo", "Inimigos mortos": "mortos",
          "Dano recebido": "recebido"}

LER = r"""(async () => { const j = document.querySelector('.hunt-analyzer-window');
  if (!j || !j.getBoundingClientRect().width || j.querySelector('.analyzer-locked')?.getBoundingClientRect().width) return null;
  // as linhas do detalhe de um char também dizem "de dano": só vale a lista, sem o botão de voltar à vista
  const pronta = () => !j.querySelector('.dps-back')?.getBoundingClientRect().width
    && [...j.querySelectorAll('.dps-row:not(.static)')].some(e => / de dano/.test(e.title));
  for (let i = 0; i < 20 && !pronta(); i++) {      // detalhe aberto ou lista ainda sendo montada: espera até 4s
    const volta = j.querySelector('.dps-back'); volta?.getBoundingClientRect().width && volta.click();
    await new Promise(ok => setTimeout(ok, 200)); }
  const pares = {};
  for (const t of j.querySelectorAll('.analyzer-section dt')) {
    const nome = t.textContent.trim(); if (!(nome in pares)) pares[nome] = t.nextElementSibling?.textContent.trim(); }
  return {relogio: j.querySelector('[data-mini=session]')?.textContent.trim(), pares,
    dano: [...j.querySelectorAll('.dps-row')].map(e => [e.innerText, e.title])}; })()"""


def inteiro(texto: str | None) -> int:
    digitos = re.sub(r"\D", "", texto or "")
    return -int(digitos or 0) if (texto or "").strip().startswith(("-", "−")) else int(digitos or 0)


def ler(abas: dict[str, Pagina]) -> dict[str, Any] | None:
    """Números acumulados da sessão do primeiro char com analisador, ou None."""
    for c in ("RP", "EK", "ED", "MS"):
        r = abas[c].js(LER)
        if not r or not r["relogio"] or "XP ganha" not in r["pares"]:
            continue
        h, m, s = (int(v) for v in r["relogio"].split(":"))
        d: dict[str, Any] = {"de": c, "segundos": h * 3600 + m * 60 + s}
        d.update({curto: inteiro(r["pares"].get(nome)) for nome, curto in CURTOS.items()})
        d["xp_bruta"] = round(inteiro(r["pares"].get("XP/h bruta")) * d["segundos"] / 3600)
        d["dano"] = {}
        for texto, titulo in r["dano"]:
            m2 = re.match(r"([\d.]+) de dano", titulo or "")
            dono = next((k for k, n in NOMES.items() if n in texto), None)
            if m2 and dono:
                d["dano"][dono] = inteiro(m2.group(1))
        return d
    return None


def contexto(b: Any) -> dict[str, Any]:
    """O que está em uso: local, arma e conjunto de cada um."""
    try:
        conhecidas = json.loads((PASTA / "proficiencia.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        conhecidas = {}
    armas, conjuntos = {}, {}
    for c, p in b.abas.items():
        nomes = [i["nome"].lower() for i in equipados(p)]
        armas[c] = next((n for n in nomes if n in conhecidas.get(c, {})), "?")
        try:
            conjuntos[c] = conjunto.em_uso(p)
        except Exception:
            conjuntos[c] = "?"
    return {"local": b.cfg["hunt"]["local"], "armas": armas, "conjuntos": conjuntos}


def trecho(antes: dict[str, Any], depois: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    """Taxas por hora entre duas leituras da mesma sessão e mesma configuração, ou o motivo de descartar."""
    seg = depois["segundos"] - antes["segundos"]
    if antes["de"] != depois["de"] or seg < 120 or depois["xp"] < antes["xp"]:
        return None, "sessão nova ou trecho curto demais"
    if antes["contexto"] != depois["contexto"]:
        return None, "arma, conjunto ou local mudou no meio"

    def por_hora(a: float, d: float) -> int:
        return round((d - a) * 3600 / seg)

    t = {"quando": time.strftime("%d/%m %H:%M"), "min": round(seg / 60, 1), "medidor": depois["de"],
         **({"nivel_medio": depois["nivel_medio"]} if depois.get("nivel_medio") else {}),
         **depois["contexto"]}
    t.update({f"{k}_h": por_hora(antes[k], depois[k]) for k in ("xp", "xp_bruta", "gold", "gasto", "saldo", "mortos", "recebido")})
    t["dps"] = {c: round((v - antes["dano"][c]) / seg) for c, v in depois["dano"].items()
                if c in antes["dano"] and v >= antes["dano"][c]}
    return t, None


def medir(b: Any) -> str:
    """Lê, fecha o trecho desde a leitura anterior e guarda esta como a próxima referência."""
    agora = ler(b.abas)
    if not agora:
        return "nenhum analisador de caçada aberto"
    if not agora["dano"]:                 # logo depois de entrar a lista ainda não chegou: não guarda leitura vazia
        return "o dano ainda não apareceu; meço na próxima volta"
    agora["contexto"] = contexto(b)
    niveis = []
    for p in b.abas.values():
        try:
            nv = p.js("(document.body.innerText.match(/LV\\s*(\\d+)/i) || [])[1] || null")
            if nv:
                niveis.append(int(nv))
        except Exception:
            pass
    if niveis:
        agora["nivel_medio"] = round(sum(niveis) / len(niveis), 1)
    try:
        antes = json.loads(ULTIMA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        antes = None
    PASTA.mkdir(exist_ok=True)
    ULTIMA.write_text(json.dumps(agora, ensure_ascii=False), encoding="utf-8")
    if not antes:
        return "primeira leitura guardada"
    t, motivo = trecho(antes, agora)
    if not t:
        return motivo or "trecho inválido"
    with open(MEDICOES, "a", encoding="utf-8") as f:
        f.write(json.dumps(t, ensure_ascii=False) + "\n")
    return f"{t['min']} min: XP {t['xp_h'] / 1e6:.1f}kk/h, saldo {t['saldo_h'] / 1e3:.0f}k/h, dano da party {sum(t['dps'].values())}/s"


def resumo() -> list[str]:
    """Média por configuração (local + armas + conjuntos), pesada pelo tempo."""
    try:
        linhas = [json.loads(x) for x in MEDICOES.read_text(encoding="utf-8").splitlines() if x.strip()]
    except OSError:
        return []
    grupos: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for t in linhas:
        chave = (t["local"], tuple(sorted(t["armas"].items())), tuple(sorted(t["conjuntos"].items())))
        grupos.setdefault(chave, []).append(t)
    saida = []
    for (local, armas, conjuntos), ts in grupos.items():
        minutos = sum(t["min"] for t in ts)

        def media(k: str) -> float:
            return sum(t[k] * t["min"] for t in ts) / minutos

        saida.append(f"- {local}, {minutos:.0f} min medidos ({ts[0]['quando']} a {ts[-1]['quando']}): "
                     f"XP {media('xp_h') / 1e6:.1f}kk/h (sem bônus de novato {media('xp_bruta_h') / 1e6:.1f}kk/h), "
                     f"gold {media('gold_h') / 1e3:.0f}k/h, gasto {media('gasto_h') / 1e3:.0f}k/h, "
                     f"saldo {media('saldo_h') / 1e3:.0f}k/h, "
                     f"dano da party {sum(sum(t['dps'].values()) * t['min'] for t in ts) / minutos:.0f}/s. "
                     f"Armas: {', '.join(f'{c} {a}' for c, a in armas)}. "
                     f"Conjuntos: {', '.join(f'{c} {a}' for c, a in conjuntos)}.")
    return saida


if __name__ == "__main__":
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] != ["resumo"]:
        import hunt
        bot: Any = hunt.Hunt(print)
        bot.log = print
        bot.conectar()
        print(medir(bot))
        print(json.dumps(json.loads(ULTIMA.read_text(encoding="utf-8")) if ULTIMA.exists() else None, ensure_ascii=False))
    print("\n".join(resumo()))
