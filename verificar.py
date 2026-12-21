"""Só lê: bênçãos e os 3 bônus da Twitch de cada char."""
from explorar import contas

ESTADO = r"""
(() => {
  const tem = c => !!document.querySelector('.hud-status-twitch-' + c);
  const bless = document.querySelector('.hud-bag-blessings');
  const sair = document.querySelector('#nav-leave-hunt');
  return {cacando: !!sair && sair.getBoundingClientRect().width > 0, transmissao: tem('loot'), seguidor: tem('follow'), espectador: tem('stamina'),
          bless: bless ? bless.innerText.trim() : null,
          player: !!document.querySelector('iframe[src*="player.twitch.tv"]')};
})()
"""


def estado(pagina):
    return pagina.js(ESTADO)


if __name__ == "__main__":
    abas = contas()
    for char in ("EK", "RP", "ED", "MS"):
        if char not in abas:
            print(f"{char}: aba não encontrada")
            continue
        e = estado(abas[char])
        # Os bônus de loot só aparecem durante a caçada; na cidade sobra o de espectador.
        esperados = ("transmissao", "seguidor", "espectador") if e["cacando"] else ("espectador",)
        faltando = [n for n in esperados if not e[n]]
        twitch = f"{len(esperados)} bônus ativo(s), {'caçando' if e['cacando'] else 'na cidade'}" if not faltando else "FALTANDO: " + ", ".join(faltando)
        print(f"{char}: bless {e['bless'] or 'não visível'} | {twitch} | player {'aberto' if e['player'] else 'FECHADO'}")
