"""Fecha a janela que travou o bot, por regra fixa (sem IA; dono, 21/12).

Só clica em botão inofensivo que esteja por cima de tudo, um por vez. Nada que compre, venda, apague,
imbua ou confirme uma compra entra na lista. A janela da Twitch nunca é fechada (perderia o bônus).
"""
import json

# a ordem é a preferência: primeiro voltar ao jogo, depois desistir/fechar, por último aceitar um aviso
ORDEM = ["Reconectar", "Tentar novamente", "Jogar", "Fechar", "Cancelar", "Agora não", "Entendi", "OK", "Ok", "Continuar"]

CLICAR = r"""((ordem) => {
  const nome = b => { const t = b.innerText.trim(); return t && t !== '×' && t !== '✕' ? t : (b.getAttribute('aria-label') || t); };
  const livres = [...document.querySelectorAll('button')].filter(b => {
    const r = b.getBoundingClientRect();
    if (!r.width || b.disabled || !ordem.includes(nome(b)) || b.closest('.twitch-window')) return false;
    // só o que está por cima: um botão coberto por outra janela não conta
    return b.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)); });
  if (!livres.length) return null;
  livres.sort((a, b) => ordem.indexOf(nome(a)) - ordem.indexOf(nome(b)));
  const b = livres[0], janela = b.closest('[role=dialog], [class*=window], [class*=modal]');
  const achado = {botao: nome(b), janela: (janela?.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 80)};
  b.click();
  return achado;
})(%s)"""


def fechar(pagina, motivo):
    """Clica no botão que a regra escolher. Devolve um texto para o log."""
    achado = pagina.js(CLICAR % json.dumps(ORDEM))
    if not achado:
        return f"travado ({motivo}): nenhum botão seguro na tela, nada clicado"
    return f"travado ({motivo}): cliquei em '{achado['botao']}' na janela '{achado['janela']}'"
