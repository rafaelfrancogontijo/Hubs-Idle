"""O mesmo bot da party 1 rodando para outra party, em pasta própria: escolhas, ajustes, registro e avisos separados.

Party nova nasce zerada. Só o que é do JOGO é compartilhado (monstros, resistências, fraquezas, preços, figuras).

Uso:  python party2.py preparar [pasta]  -> cria/atualiza a pasta (não liga nada)
      python party2.py                   -> prepara e liga o bot da FARM (pasta party2)
"""
from __future__ import annotations

import _winapi
import json
import os
import runpy
import shutil
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PASTA = AQUI / "party2"
# conhecimento do jogo (igual para todo mundo); estado, escolhas e histórico NÃO são copiados
DO_JOGO = ("bosses.json", "conhecimento/monstros.json", "conhecimento/bosses_jogo.json", "conhecimento/loot_bosses.json",
           "conhecimento/precos_itens.json", "conhecimento/catalogo.json", "conhecimento/descricoes.json",
           "conhecimento/armas.json", "conhecimento/bosses_ordem_jogo.json",
           "conhecimento/palavras_magias.json", "conhecimento/teste_elementos.json", "conhecimento/slots_itens.json",
           "conhecimento/magias.md")
FIGURAS = ("icones", "icones_anim", "figuras_animadas", "jogo", "magias_jogo")


def _ler(arq: Path, padrao):
    try:
        return json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return padrao


def _gravar(arq: Path, dados) -> None:
    arq.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")


def config_inicial(base: dict, farm: dict) -> dict:
    """A forma da configuração da party 1, sem nenhuma escolha dela. `nunca_despachar` fica: protege item raro."""
    cfg = json.loads(json.dumps(base))
    cfg["hunt"].update({"local": farm.get("local", cfg["hunt"].get("local")), "lider": "EK", "preparo_completo": True, "escudo_hp": {}})
    for chave in ("itens", "guardar", "imbuements_por_local", "conjuntos_por_local", "ajustes"):
        cfg[chave] = {}
    for chave in ("vender", "sempre_depot", "bosses_pular"):
        cfg[chave] = []
    return cfg


def _novo(origem: Path, destino: Path) -> None:
    """Copia só se a party principal aprendeu algo depois: não apaga o que a outra descobriu."""
    if origem.exists() and (not destino.exists() or origem.stat().st_mtime > destino.stat().st_mtime):
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origem, destino)


def compartilhar(pasta: Path, nome: str) -> None:
    """A figura é do jogo: a pasta da party é só um atalho (junção do Windows) para a da party principal.
    A pasta antiga, se houver, fica ao lado como "<nome>.antigo"; nada é apagado."""
    comum, local = AQUI / "conhecimento" / nome, pasta / "conhecimento" / nome
    comum.mkdir(parents=True, exist_ok=True)
    if os.path.isjunction(local):
        return
    if local.exists():
        for arq in local.glob("*"):                      # o que só esta party tinha passa a valer para todas
            if arq.is_file() and not (comum / arq.name).exists():
                shutil.copy2(arq, comum / arq.name)
        try:
            local.rename(local.with_name(nome + ".antigo"))
        except OSError:
            return                                       # em uso agora: tenta na próxima vez
    _winapi.CreateJunction(str(comum), str(local))


def preparar(pasta: Path = PASTA) -> Path:
    (pasta / "conhecimento").mkdir(parents=True, exist_ok=True)
    for arq in AQUI.glob("*.py"):                        # o código é sempre o da party 1
        shutil.copy2(arq, pasta / arq.name)
    shutil.copytree(AQUI / "motor", pasta / "motor", dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.bak*"))
    for nome in DO_JOGO:
        _novo(AQUI / nome, pasta / nome)
    for nome in FIGURAS:
        compartilhar(pasta, nome)
    farm = _ler(AQUI / "farm.json", {}) if pasta == PASTA else {}
    # sem party.json a pasta seria tomada pela party 1: party sem bot aponta para uma tela que não existe
    _gravar(pasta / "party.json", {"contas": {"EK": "FARM"}, "nomes": {"EK": farm.get("nome", "Conta FARM").title()},
                                   "perguntar_gasto": True, "trava": 9230} if pasta == PASTA
            else {"contas": {"EK": "__sem_bot__"}, "perguntar_gasto": True, "trava": 9240})
    if not (pasta / "config.json").exists():             # só na criação: depois as escolhas são dela
        _gravar(pasta / "config.json", config_inicial(_ler(AQUI / "config.json", {}), farm))
        _gravar(pasta / "conhecimento" / "bosses_escolha.json", {"pular": _ler(AQUI / "conhecimento" / "bosses_jogo.json", []), "novos": []})
        _gravar(pasta / "conhecimento" / "imbuements.json", {c: False for c in ("EK", "RP", "ED", "MS")})  # sem gastar até marcar
    return pasta


if __name__ == "__main__":
    args = sys.argv[1:]
    pasta = preparar(AQUI / Path(args[1]).name if len(args) > 1 else PASTA)
    if "preparar" not in args:
        sys.path.insert(0, str(pasta))
        for nome in [m for m in sys.modules if m in ("explorar", "hunt", "bosses", "motor")]:
            del sys.modules[nome]
        runpy.run_path(str(pasta / "bot_hub.py"), run_name="__main__")
