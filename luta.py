﻿import time
from explorar import contas
abas = contas()
VIDA = r"""(() => { const b = [...document.querySelectorAll('.hud-bar')].map(e => (e.textContent.match(/([\d.]+)\s*\/\s*([\d.]+)/) || []).slice(1).map(v => +v.replace(/\D/g, ''))).filter(a => a.length);
  const pct = a => a ? Math.round(100 * a[0] / a[1]) : null;
  const boss = document.querySelector('.boss-hud');
  return {hp: pct(b[0]), mana: pct(b[1]), luta: !!(boss && boss.getBoundingClientRect().width), boss: boss?.innerHTML.match(/width:\s*([\d.]+)%/)?.[1]}; })()"""
DESISTIR = "[...document.querySelectorAll('button')].find(e=>/DESISTIR DO BOSS/i.test(e.innerText)&&e.getBoundingClientRect().width)?.click()"
inicio = time.time()
while time.time() - inicio < 90:
    s = {c: p.js(VIDA) for c, p in abas.items()}
    print(f"{time.time()-inicio:3.0f}s boss {s['EK'].get('boss')}% |", "  ".join(f"{c} hp{v['hp']} mp{v['mana']}" for c, v in s.items()), flush=True)
    if any(v["luta"] and v["hp"] is not None and v["hp"] <= 20 for v in s.values()):
        for p in abas.values():
            p.js(DESISTIR)
        print("DESISTI DO BOSS: alguém com 20% de vida"); break
    if not any(v["luta"] for v in s.values()):
        print("a luta acabou"); break
    time.sleep(5)
open("luta.png", "wb").write(abas["EK"].screenshot())

