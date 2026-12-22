"""O que o jogo mostra de cada magia na lista do editor de barra.

O símbolo é do jogo (conhecimento/magias_jogo, compartilhada entre as parties). O texto traz o dano, que muda com o
nível do personagem: fica em conhecimento/magias_info.json de cada party, por personagem.
"""
from __future__ import annotations

import base64
import json
from pathlib import Path

import arquivo_seguro

ICONES = Path(__file__).parent / "conhecimento" / "magias_jogo"
ARQUIVO = Path(__file__).parent / "conhecimento" / "magias_info.json"

# escolher na lista só destaca a magia (quem salva é o botão Salvar, que aqui não é usado)
LER = r"""(async (nomes, temIcone) => { const saida = {};
  for (const nome of nomes) {
    const e = [...document.querySelectorAll('.action-choice')].find(e => e.querySelector('.action-choice-name')?.innerText.trim() === nome);
    if (!e) continue;
    e.click(); await new Promise(ok => setTimeout(ok, 40));
    const d = document.querySelector('.action-details');
    if (d?.querySelector('.action-detail-name')?.innerText.trim() !== nome) continue;
    const r = {slug: e.dataset.actionId, figura: '',
      texto: d.innerText.split('\n').map(t => t.trim()).filter(t => t && !/pr[eé]via/i.test(t)).join('\n')};
    const u = e.querySelector('img')?.src;
    if (u && !temIcone.includes(r.slug)) { const b = await (await fetch(u, {cache: 'force-cache'})).blob();
      r.figura = await new Promise(ok => { const l = new FileReader(); l.onload = () => ok(l.result); l.readAsDataURL(b); }); }
    saida[nome] = r; }
  return saida; })(%s, %s)"""


def colher(p, char: str, nomes) -> None:
    """Com a lista do editor aberta: guarda texto e símbolo de cada magia."""
    try:
        tem = [a.stem for a in ICONES.glob("*.gif")]
        lidas = p.js(LER % (json.dumps(list(nomes)), json.dumps(tem))) or {}
    except Exception as erro:                           # sem isto a janela mostra só o nome
        print(f"{char}: {erro}")
        return
    ICONES.mkdir(parents=True, exist_ok=True)
    novas = {}
    for nome, d in lidas.items():
        if d["figura"]:
            (ICONES / f"{d['slug']}.gif").write_bytes(base64.b64decode(d["figura"].split(",", 1)[1]))
        novas[nome] = {"texto": d["texto"], "icone": f"{d['slug']}.gif"}
    if novas:
        with arquivo_seguro.travado(ARQUIVO):
            tudo = arquivo_seguro.ler(ARQUIVO, {})
            tudo.setdefault(char, {}).update(novas)
            arquivo_seguro.gravar(ARQUIVO, tudo)
