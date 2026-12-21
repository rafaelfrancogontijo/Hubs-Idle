﻿"""Só lê: mostra as ofertas de venda de um item no leilão (precisa estar com o leilão aberto no EK)."""
import sys
import time

from explorar import contas

FOCAR = r"""(()=>{const i=[...document.querySelectorAll('input')].find(e=>/buscar itens/i.test(e.placeholder)&&e.getBoundingClientRect().width);
 if(!i) return false; i.focus(); i.select(); return true})()"""
ITEM = r"""(nome=>{const a=[...document.querySelectorAll('button,[role=button],li,div')].filter(e=>e.getBoundingClientRect().width
 && e.innerText && e.innerText.trim().split('\n')[0].toLowerCase()===nome && e.getBoundingClientRect().x<850 && e.querySelector('canvas,img'));
 if(!a.length) return false; a[a.length-1].click(); return true})"""
TELA = r"""(()=>{const b=[...document.querySelectorAll('*')].find(e=>e.children.length===0&&/ofertas de venda/i.test(e.innerText||'')&&e.getBoundingClientRect().x>1000);
 let w=b; for(let i=0;i<2&&w;i++) w=w.parentElement; return w?w.innerText.split('\n').filter(Boolean).slice(0,26).join(' | '):'?'})()"""

if __name__ == "__main__":
    p = contas()["EK"]
    for nome in sys.argv[1:]:
        if not p.js(FOCAR):
            sys.exit("leilão não está aberto")
        p.chamar("Input.insertText", text=nome)
        time.sleep(2)
        if not p.js(f"{ITEM}({nome!r})"):
            print(f"{nome}: não encontrado")
            continue
        time.sleep(2.5)
        print(f"== {nome}: {p.js(TELA)}")
