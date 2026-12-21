"""JSON que não se perde: grava em arquivo temporário e troca de uma vez, com a versão anterior em .bak.
Arquivo ilegível nunca é sobrescrito: é separado como .ruim e a leitura usa o .bak.

Os 4 chars rodam em paralelo (cdp.juntos): duas threads gravando o mesmo arquivo davam
WinError 32 no os.replace (19/12, "ED com o Magic Shield errado"). Por isso:
- cada gravação usa um .tmp com nome único e passa por uma trava por arquivo;
- o os.replace tenta de novo por alguns instantes (antivírus/indexador também travam);
- quem lê, muda e grava usa `with travado(arquivo):` para não apagar o que outra thread gravou."""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import threading
import time
from typing import Any, Iterator, TypeVar

T = TypeVar("T")

_TRAVAS: dict[str, threading.RLock] = {}
_TRAVA_DAS_TRAVAS = threading.Lock()
TENTATIVAS = 20
PAUSA = 0.1         # 20 x 0,1 s: até ~2 s esperando o arquivo ser solto


def _trava(arquivo: Path) -> threading.RLock:
    chave = os.path.normcase(os.path.abspath(arquivo))
    with _TRAVA_DAS_TRAVAS:
        return _TRAVAS.setdefault(chave, threading.RLock())


@contextmanager
def travado(arquivo: Path) -> Iterator[None]:
    """Ler, mudar e gravar sem outra thread do bot gravar no meio."""
    with _trava(Path(arquivo)):
        yield


def _bak(arquivo: Path) -> Path:
    return arquivo.with_name(arquivo.name + ".bak")


def _insistir(acao, *args) -> None:
    for tentativa in range(TENTATIVAS):
        try:
            return acao(*args)
        except PermissionError:          # WinError 32 / 5: arquivo preso por um instante
            if tentativa == TENTATIVAS - 1:
                raise
            time.sleep(PAUSA)


def ler(arquivo: Path, vazio: T) -> Any:
    with travado(arquivo):
        for caminho in (arquivo, _bak(arquivo)):
            try:
                return json.loads(caminho.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
    return vazio


def gravar(arquivo: Path, dados: Any) -> None:
    arquivo = Path(arquivo)
    with travado(arquivo):
        arquivo.parent.mkdir(exist_ok=True)
        if arquivo.exists():
            try:
                json.loads(arquivo.read_text(encoding="utf-8"))     # erro de leitura do disco: sobe e não grava nada
                _insistir(shutil.copyfile, arquivo, _bak(arquivo))
            except ValueError:
                _insistir(os.replace, arquivo, arquivo.with_name(f"{arquivo.name}.{time.strftime('%d%m-%H%M%S')}.ruim"))
        temporario = arquivo.with_name(f"{arquivo.name}.{os.getpid()}-{threading.get_ident()}-{time.time_ns()}.tmp")
        try:
            temporario.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
            _insistir(os.replace, temporario, arquivo)
        finally:
            if temporario.exists():
                try:
                    temporario.unlink()
                except OSError:
                    pass
