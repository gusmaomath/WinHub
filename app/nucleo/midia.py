"""Servidor local, só de leitura: cena dos monitores, arquivos da biblioteca, fontes e dados dos widgets.

Páginas "web" (código de terceiros) são servidas por outro nome de host e outra chave. Para o navegador
é outra origem: elas não conseguem ler a cena, a biblioteca nem os dados.
"""
import json
import mimetypes
import os
import re
import secrets
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from nucleo import idioma
from nucleo.caminhos import CENA, INTERFACE, PASTA_FONTES

PORTA = int(os.environ.get("WINHUB_PORTA") or 8761)  # também serve de trava de instância única
CHAVE = secrets.token_urlsafe(16)
CHAVE_WEB = secrets.token_urlsafe(16)
BASE = f"http://127.0.0.1:{PORTA}/{CHAVE}"

mimetypes.add_type("font/ttf", ".ttf")
mimetypes.add_type("font/otf", ".otf")
mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("text/javascript", ".js")

_arquivos = {}  # nome público -> caminho
_paginas = {}  # id -> arquivo inicial da página web
fornecer = {"dados": lambda querem: {}, "cena": lambda tela: {}, "fontes": Path(".")}


def publicar(ident, caminho):
    """Devolve o endereço de um arquivo da biblioteca (ou de uma página web)."""
    caminho = Path(caminho)
    if caminho.suffix.lower() in (".html", ".htm"):
        _paginas[ident] = caminho
        return f"http://localhost:{PORTA}/{CHAVE_WEB}/{ident}/{quote(caminho.name)}"
    nome = ident + caminho.suffix.lower()
    _arquivos[nome] = caminho
    return f"{BASE}/lib/{quote(nome)}"


class Pedido(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        url = urlsplit(self.path)
        partes = unquote(url.path).split("/", 3)
        if len(partes) < 3:
            return self.send_error(404)
        host, chave, resto = self.headers.get("Host"), partes[1], partes[2]
        nome = partes[3] if len(partes) == 4 else ""
        if host == f"localhost:{PORTA}" and chave == CHAVE_WEB and resto in _paginas:
            raiz = _paginas[resto].parent.resolve()
            alvo = (raiz / nome).resolve()
            if alvo.is_relative_to(raiz) and alvo.is_file():
                return self._arquivo(alvo)
        if host != f"127.0.0.1:{PORTA}" or chave != CHAVE:
            return self.send_error(404)
        if resto == "dados":
            return self._json(fornecer["dados"](set(url.query.split(","))))
        if resto in ("cena", "busca") and nome == "idioma.js":
            return self._texto(idioma.script(), "text/javascript; charset=utf-8")
        if resto == "cena.json":
            return self._json(fornecer["cena"](url.query))
        if resto == "cena" and nome in ("cena.html", "cena.js", "cena.css", "vidro.js", "animados.js", "relogio.js", "efeitos.js", "imagem.js", "molduras.js", "molduras.css", "paineis.js", "paineis.css"):
            return self._arquivo(CENA / nome)
        if resto == "lib" and nome in _arquivos:
            return self._arquivo(_arquivos[nome])
        if resto == "fontes" and nome == Path(nome).name:
            propria = fornecer["fontes"] / nome  # a importada pela pessoa vale sobre a que veio junto
            return self._arquivo(propria if propria.is_file() else PASTA_FONTES / nome, qualquer_origem=True)
        if resto == "busca" and nome in ("lancador.html", "vidro.js"):
            return self._arquivo(INTERFACE / "lancador.html" if nome == "lancador.html" else CENA / "vidro.js")
        self.send_error(404)

    def _json(self, dados):
        self._texto(json.dumps(dados), "application/json")

    def _texto(self, conteudo, tipo):
        texto = conteudo.encode()
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(texto)))
        self.end_headers()
        self.wfile.write(texto)

    def _arquivo(self, caminho, qualquer_origem=False):
        try:
            total = caminho.stat().st_size
        except OSError:
            return self.send_error(404)
        inicio, fim = 0, total - 1
        faixa = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if faixa and any(faixa.groups()):  # o vídeo pede pedaços do arquivo
            a, b = faixa.groups()
            if a:
                inicio, fim = int(a), min(int(b), fim) if b else fim
            else:
                inicio = max(total - int(b), 0)
            if inicio > fim:
                return self.send_error(416)
        self.send_response(206 if faixa else 200)
        self.send_header("Content-Type", mimetypes.guess_type(caminho.name)[0] or "application/octet-stream")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(fim - inicio + 1))
        self.send_header("Referrer-Policy", "no-referrer")  # a chave não vaza para páginas de terceiros
        if qualquer_origem:
            self.send_header("Access-Control-Allow-Origin", "*")
        if faixa:
            self.send_header("Content-Range", f"bytes {inicio}-{fim}/{total}")
        self.end_headers()
        try:
            with caminho.open("rb") as f:
                f.seek(inicio)
                resta = fim - inicio + 1
                while resta > 0 and (bloco := f.read(min(resta, 1 << 20))):
                    self.wfile.write(bloco)
                    resta -= len(bloco)
        except OSError:
            pass  # a página foi fechada no meio


class _Servidor(ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True


def iniciar():
    """Levanta OSError se o programa já estiver aberto."""
    servidor = _Servidor(("127.0.0.1", PORTA), Pedido)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    return servidor
