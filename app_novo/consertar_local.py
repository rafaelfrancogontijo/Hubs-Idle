"""Compila e devolve os erros ao modelo local até compilar (no máximo 4 voltas).

Uso: python consertar_local.py AccountCard.cs [modelo]
"""
import pathlib
import subprocess
import sys

AQUI = pathlib.Path(__file__).parent
sys.path.insert(0, str(AQUI.parent))
from ia_local import pedir  # noqa: E402

DICAS = """Rules: C# 5 only (no $"", no ?., no =>members, no auto-property initializers).
The GDI+ path class is System.Drawing.Drawing2D.GraphicsPath (never "Path"). Measure text with
e.Graphics.MeasureString(text, font) (Font has no MeasureString). Draw text at float positions with DrawString(..., x, y).
Keep the class name, namespace and public members. Output ONLY the whole corrected file."""


def compilar():
    r = subprocess.run(["powershell", "-NoProfile", "-File", str(AQUI / "compilar.ps1"), "-Saida", "HunteraHub_novo.exe"],
                       capture_output=True, text=True, errors="ignore", cwd=AQUI)
    return [linha for linha in r.stdout.splitlines() if ": error" in linha]


arquivo = AQUI / sys.argv[1]
modelo = sys.argv[2] if len(sys.argv) > 2 else "qwen3.5:9b"
for volta in range(5):
    erros = [e for e in compilar() if e.startswith(arquivo.name)]
    print(f"volta {volta}: {len(erros)} erro(s)", flush=True)
    if not erros or volta == 4:
        break
    codigo = arquivo.read_text(encoding="utf-8")
    numerado = codigo.splitlines()
    detalhes = [f"{e}\n   line: {numerado[int(e.split('(')[1].split(',')[0]) - 1].strip()}" for e in erros[:12]]
    arquivo.write_text(pedir(f"{DICAS}\n\nCompiler errors:\n" + "\n".join(detalhes) + f"\n\nFile:\n{codigo}", modelo),
                       encoding="utf-8")
