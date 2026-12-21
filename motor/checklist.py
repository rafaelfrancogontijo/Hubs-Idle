"""Portão pré-saída estilo ZeroBot e monitor em tempo real de suprimentos críticos."""
from __future__ import annotations

from typing import Any, Mapping, Protocol

from cdp import Pagina, juntos
from motor import defesa, inventario
from motor.modelos import ChecklistItem, ChecklistResultado, PlanoDefensivo


class ControladorBot(Protocol):
    abas: dict[str, Pagina]
    cfg: dict[str, Any]

    def log(self, texto: str) -> None: ...
    def estados(self) -> dict[str, dict[str, Any]]: ...
    def tentar(self, descricao: str, funcao: Any, *args: Any) -> Any: ...
    def preparar(self) -> bool: ...
    def conferir_equipamento(self) -> bool: ...
    def aceitar_tudo(self) -> None: ...
    def alvos(self) -> None: ...


# Dono (20/12): might ring e stone skin amulet são de boss. Na caçada não gastam, e faltar não é motivo
# para voltar à cidade (em 20/12 o EK ficou com eles vestidos e o bot voltou a cada 6 min comprando SSA).
SO_BOSS: tuple[str, ...] = ("might ring", "stone skin amulet")


def suprimentos_criticos(
    abas: Mapping[str, Pagina],
    cfg: Mapping[str, Any],
    minimo_absoluto: int | None = None,
) -> list[str]:
    """Verifica na Bolsa se algum item contínuo configurado caiu abaixo do mínimo de segurança.

    Só dispara quando a Bolsa inteira foi lida sem nomes vazios, evitando falsos positivos.
    """
    limite_cfg = int(cfg.get("limites", {}).get("repor_na_cacada_minimo", 2))
    piso = limite_cfg if minimo_absoluto is None else minimo_absoluto
    if piso <= 0:
        return []
    faltas: list[str] = []
    itens_cfg = cfg.get("itens", {})
    for c, pag in abas.items():
        alvos = itens_cfg.get(c, [])
        if not alvos:
            continue
        bolsa_lida = inventario.ler_bolsa(pag)
        if not bolsa_lida or any(not (i.get("nome") or "").strip() for i in bolsa_lida):
            continue
        for alvo in alvos:
            nome = str(alvo.get("nome") or "").strip().lower()
            minimo_item = int(alvo.get("minimo", 0))
            if not nome or minimo_item <= 0 or nome in SO_BOSS:
                continue
            qtd = sum(int(i.get("qtd", 0)) for i in bolsa_lida if str(i.get("nome") or "").strip().lower() == nome)
            critico = min(piso, max(1, minimo_item // 5))
            if qtd <= critico:
                faltas.append(f"{c} com {qtd}x {nome} (mínimo crítico {critico})")
    return faltas


def executar_checklist_pre_cacada(
    bot: ControladorBot,
    plano_def: PlanoDefensivo | None = None,
) -> ChecklistResultado:
    """Executa todas as etapas obrigatórias antes de iniciar uma caçada.

    Reprova e bloqueia a saída com motivo explícito se qualquer item crítico falhar.
    """
    itens: list[ChecklistItem] = []
    falhas: list[str] = []

    if not bot.preparar():
        itens.append(ChecklistItem("cidade", "PARTY", False, "falha em preparar() (bless/itens/party)"))
        falhas.append("preparação de cidade falhou")
        return ChecklistResultado(ok=False, itens=itens, falhas=falhas)
    itens.append(ChecklistItem("cidade", "PARTY", True, "4/4 bless, suprimentos, imbuements base e party ok"))

    if not bot.conferir_equipamento():
        itens.append(ChecklistItem("equipamento", "PARTY", False, "arma, imbuement ou conjunto incompleto"))
        falhas.append("equipamento/conjunto/utamo não conferiu")
        return ChecklistResultado(ok=False, itens=itens, falhas=falhas)

    det = plano_def.motivo if plano_def else "padrão"
    itens.append(ChecklistItem("equipamento", "PARTY", True, f"armas, imbuements, Utamo e conjuntos ({det})"))

    bot.aceitar_tudo()
    bot.alvos()
    itens.append(ChecklistItem("party", "PARTY", True, "aceitar tudo + alvos conferidos"))

    bot.log(
        f"checklist pré-caçada OK ({bot.cfg.get('hunt', {}).get('local', '?')}): "
        "4/4 bless, suprimentos, armas, imbuements, Utamo e party"
    )
    return ChecklistResultado(ok=True, itens=itens, falhas=falhas)


def shields_party(abas: Mapping[str, Pagina]) -> dict[str, tuple[int | None, int | None]]:
    """Lê o escudo mágico atual/máximo de ED e MS sem bloquear a party."""
    magos = [c for c in ("ED", "MS") if c in abas]
    return juntos(magos, lambda c: defesa.ler_shield_hud(abas[c]))
