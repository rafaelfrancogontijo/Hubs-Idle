"""Lê (sem mudar nada) as barras de equipamento de cada personagem. Uso: python barras_ler.py"""
import json, sys, time
import cdp

LER = r"""(async()=>{
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  if(!document.querySelector('.ammo-picker .equip-bars-tab')){ document.querySelector('.jewel-chip')?.click(); await sleep(1500); }
  const out={};
  for(const tab of document.querySelectorAll('.ammo-picker .equip-bars-tab')){
    tab.click(); await sleep(350);
    const rows=[...document.querySelectorAll('.ammo-picker .ammo-row')].filter(r=>!r.hidden);
    const lista=[];
    for(const r of rows){
      r.click(); await sleep(250);
      const det=document.querySelector('.ammo-picker .ammo-detail, .ammo-picker [class*=ammo-rule-table]');
      lista.push({peca:r.querySelector('.ammo-row-name')?.innerText.trim(), ligada:r.querySelector('.ammo-rule-switch')?.getAttribute('aria-checked')==='true',
        qtd:r.querySelector('.rule-bar-row-count')?.innerText, regra:(det?det.innerText.replace(/\n+/g,' | '):'').slice(0,400)});
    }
    out[tab.dataset.slot]=lista;
  }
  document.querySelector('.ammo-picker-dismiss')?.click();
  return out;
})()"""

def main():
    for a in cdp.listar_paginas(9223):
        p = cdp.Pagina(a["webSocketDebuggerUrl"], timeout=60)
        nome = (p.js("document.querySelector('.header-character-id')?.innerText") or "").split("\n")[0]
        if "FARM" in nome.upper() and "--farm" not in sys.argv:
            continue
        print("=====", nome)
        r = p.js(LER)
        for slot, lista in (r or {}).items():
            if lista:
                print(" ", slot)
                for x in lista: print("    ", x)
if __name__ == "__main__":
    main()
