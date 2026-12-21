﻿"""Desenha o ícone do bot (espadas cruzadas num escudo) e grava icone.ico."""
import math
import struct
import zlib
from pathlib import Path


def dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def escudo(x, y, m):
    """Dentro do escudo encolhido em m (coordenadas 0..1)."""
    if not (0.10 + m <= x <= 0.90 - m and y >= 0.07 + m):
        return False
    if y <= 0.50:
        return True
    t = (y - 0.50) / (0.45 - m * 1.3)
    return t < 1 and abs(x - 0.5) <= (0.40 - m) * math.sqrt(1 - t * t)


def cor(x, y):
    c = None
    if escudo(x, y, 0):
        c = (240, 190, 70)
    if escudo(x, y, 0.045):
        k = (y - 0.1) / 0.85
        c = (int(52 - 30 * k), int(70 - 42 * k), int(150 - 80 * k))
    for lado in (1, -1):
        u = 0.5 + (x - 0.5) * lado
        if dist(u, y, 0.29, 0.24, 0.66, 0.66) < 0.040:          # lâmina
            c = (232, 238, 248) if dist(u, y, 0.29, 0.24, 0.66, 0.66) > 0.010 else (160, 175, 200)
        if dist(u, y, 0.58, 0.72, 0.73, 0.58) < 0.030:          # guarda
            c = (250, 205, 80)
        if dist(u, y, 0.67, 0.67, 0.75, 0.76) < 0.026:          # cabo
            c = (140, 70, 40)
        if math.hypot(u - 0.765, y - 0.775) < 0.042:            # pomo
            c = (250, 205, 80)
    if math.hypot(x - 0.5, y - 0.475) < 0.062:                  # gema
        c = (110, 30, 160) if math.hypot(x - 0.48, y - 0.455) > 0.02 else (225, 170, 255)
    return c


def png(n, s=3):
    linhas = bytearray()
    for j in range(n):
        linhas.append(0)
        for i in range(n):
            pontos = [cor((i + (a + .5) / s) / n, (j + (b + .5) / s) / n) for a in range(s) for b in range(s)]
            cheios = [p for p in pontos if p]
            rgb = [sum(p[k] for p in cheios) // len(cheios) for k in range(3)] if cheios else [0, 0, 0]
            linhas += bytes(rgb + [255 * len(cheios) // (s * s)])
    bloco = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return (b"\x89PNG\r\n\x1a\n" + bloco(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0))
            + bloco(b"IDAT", zlib.compress(bytes(linhas), 9)) + bloco(b"IEND", b""))


if __name__ == "__main__":
    aqui = Path(__file__).parent
    tamanhos = (256, 48, 32, 16)
    imagens = [png(n) for n in tamanhos]
    pos = 6 + 16 * len(imagens)
    cab = struct.pack("<HHH", 0, 1, len(imagens))
    for n, img in zip(tamanhos, imagens):
        cab += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(img), pos)
        pos += len(img)
    (aqui / "icone.ico").write_bytes(cab + b"".join(imagens))
    (aqui / "icone.png").write_bytes(imagens[0])
    print("icone.ico gravado")
