"""Volta a vigiar o boss em andamento e segue a fila. Uso: python retomar.py "Boss atual" "Próximo" ..."""
import sys

import bosses
import hunt

atual, resto = sys.argv[1], sys.argv[2:]
b = hunt.Hunt(lambda t: print(t, flush=True))
b.conectar()
morreu = False
if b.abas["EK"].js(bosses.VIDA)["luta"]:
    resultado = bosses.lutar(b, atual)
    if resultado == "fim":
        bosses.recolher(b, atual)
    else:
        b.formar_party()
        morreu = resultado == "morte"
if morreu:
    b.log(f"bosses interrompidos: alguém morreu no {atual}")
elif resto:
    bosses.rodar(b, resto)
