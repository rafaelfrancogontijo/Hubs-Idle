"""Cliente mínimo do Chrome DevTools Protocol, só com a biblioteca padrão."""
from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor
import json
import os
import socket
import struct
import threading
import time
from typing import Any, Callable, Iterable, TypeVar
import urllib.request
from urllib.parse import urlparse

T = TypeVar("T")
R = TypeVar("R")

PORTA = int(os.environ.get("HUNTERA_PORTA", 9222))    # 9222 = Idle Labs; 9223 = Huntera Hub


def listar_paginas(porta: int = PORTA, filtro: str = "huntera.com.br") -> list[dict[str, Any]]:
    abridor = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with abridor.open(f"http://127.0.0.1:{porta}/json/list", timeout=5) as r:
        alvos = json.load(r)
    return [a for a in alvos if a.get("type") in ("page", "webview") and filtro in a.get("url", "")]


class Pagina:
    def __init__(self, ws_url: str, timeout: float = 45) -> None:
        u = urlparse(ws_url)
        self.sock: socket.socket = socket.create_connection((u.hostname, u.port), timeout=timeout)
        chave = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((
            f"GET {u.path} HTTP/1.1\r\nHost: {u.netloc}\r\nUpgrade: websocket\r\n"
            f"Connection: Upgrade\r\nSec-WebSocket-Key: {chave}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n").encode())
        self.buf: bytes = b""
        while b"\r\n\r\n" not in self.buf:
            self.buf += self._receber()
        cabecalho, self.buf = self.buf.split(b"\r\n\r\n", 1)
        if b" 101 " not in cabecalho.split(b"\r\n")[0]:
            raise ConnectionError(cabecalho.decode(errors="replace"))
        self._timeout: float = timeout
        self._lock: threading.Lock = threading.Lock()
        self.seq: int = 0

    def _receber(self) -> bytes:
        dados = self.sock.recv(65536)
        if not dados:
            raise ConnectionError("conexão fechada pelo Idle Labs")
        return dados

    def _ler(self, n: int) -> bytes:
        while len(self.buf) < n:
            self.buf += self._receber()
        parte, self.buf = self.buf[:n], self.buf[n:]
        return parte

    def _enviar(self, payload: bytes, opcode: int = 1) -> None:
        n, mascara = len(payload), os.urandom(4)
        if n < 126:
            cab = struct.pack("!BB", 0x80 | opcode, 0x80 | n)
        elif n < 65536:
            cab = struct.pack("!BBH", 0x80 | opcode, 0xFE, n)
        else:
            cab = struct.pack("!BBQ", 0x80 | opcode, 0xFF, n)
        corpo = bytes(b ^ mascara[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(cab + mascara + corpo)

    def _mensagem(self) -> dict[str, Any]:
        partes = b""
        while True:
            b1, b2 = self._ler(2)
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack("!H", self._ler(2))[0]
            elif n == 127:
                n = struct.unpack("!Q", self._ler(8))[0]
            dados, opcode = self._ler(n), b1 & 0x0F
            if opcode == 9:                     # ping
                self._enviar(dados, 10)
            elif opcode == 8:
                raise ConnectionError("websocket encerrado")
            elif opcode in (0, 1, 2):
                partes += dados
                if b1 & 0x80:
                    return json.loads(partes)

    def chamar(self, metodo: str, **params: Any) -> dict[str, Any]:
        with self._lock:
            self.seq += 1
            self._enviar(json.dumps({"id": self.seq, "method": metodo, "params": params}).encode())
            fim = time.monotonic() + self._timeout
            while True:
                if time.monotonic() > fim:
                    raise TimeoutError(f"{metodo}: tempo esgotado")
                msg = self._mensagem()
                if msg.get("id") == self.seq:
                    if "error" in msg:
                        raise RuntimeError(f"{metodo}: {msg['error']['message']}")
                    return msg.get("result", {})

    def js(self, expressao: str) -> Any:
        r = self.chamar("Runtime.evaluate", expression=expressao,
                        returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"].get("text", "erro de JavaScript"))
        return r["result"].get("value")

    def esperar(self, expressao: str, timeout: float = 10.0, intervalo: float = 0.15) -> Any:
        """Reavalia a expressão JS até devolver valor verdadeiro ou estourar o prazo."""
        fim = time.monotonic() + timeout
        while True:
            valor = self.js(expressao)
            if valor:
                return valor
            if time.monotonic() >= fim:
                return None
            time.sleep(intervalo)

    def screenshot(self) -> bytes:
        return base64.b64decode(self.chamar("Page.captureScreenshot", format="png")["data"])

    def fechar(self) -> None:
        self.sock.close()


def juntos(itens: Iterable[T], funcao: Callable[[T], R]) -> dict[T, R]:
    """Executa funcao(item) em paralelo para cada item (ex.: as 4 abas ao mesmo tempo)."""
    itens = list(itens)
    if len(itens) <= 1:
        return {x: funcao(x) for x in itens}
    with ThreadPoolExecutor(max_workers=len(itens)) as pool:
        futuros = {x: pool.submit(funcao, x) for x in itens}
        return {x: f.result() for x, f in futuros.items()}
