"""Servidor local só de leitura: entrega o papel de parede escolhido a cada monitor.

Fica separado da tela de ajustes: um papel de parede "web" é código de terceiros
e aqui não há nenhuma função do programa para ele chamar.
"""
import json
import mimetypes
import re
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

PORTA = 8761  # também serve de trava de instância única
CHAVE = secrets.token_urlsafe(12)
_escolhas = {}  # número da tela -> {"tipo", "arquivo"}

PAGINA = """<!doctype html><meta charset="utf-8">
<style>html,body{margin:0;height:100%;overflow:hidden;background:#000}
video,img{width:100%;height:100%;object-fit:cover;display:block}</style>
<body><script>
const d=__DADOS__;
const e=document.createElement(d.tipo==="video"?"video":"img");
if(d.tipo==="video"){e.autoplay=e.loop=e.muted=e.playsInline=true}
e.src="arquivo";document.body.append(e);
window.pausar=p=>{if(d.tipo==="video")p?e.pause():e.play()};
</script>"""


def publicar(tela, tipo, arquivo):
    _escolhas[str(tela)] = {"tipo": tipo, "arquivo": Path(arquivo)}


def endereco(tela):
    item = _escolhas[str(tela)]
    nome = item["arquivo"].name if item["tipo"] == "web" else "pagina"
    return f"http://127.0.0.1:{PORTA}/{CHAVE}/{tela}/{quote(nome)}"


class Pedido(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        partes = unquote(urlsplit(self.path).path).split("/", 3)
        if (self.headers.get("Host") != f"127.0.0.1:{PORTA}" or len(partes) != 4
                or partes[1] != CHAVE or partes[2] not in _escolhas):
            return self.send_error(404)
        item, nome = _escolhas[partes[2]], partes[3]
        if item["tipo"] != "web":
            if nome == "pagina":
                texto = PAGINA.replace("__DADOS__", json.dumps({"tipo": item["tipo"]}))
                return self._bytes(texto.encode(), "text/html; charset=utf-8")
            return self._arquivo(item["arquivo"]) if nome == "arquivo" else self.send_error(404)
        raiz = item["arquivo"].parent.resolve()
        alvo = (raiz / nome).resolve()
        if not alvo.is_relative_to(raiz) or not alvo.is_file():
            return self.send_error(404)
        self._arquivo(alvo)

    def _bytes(self, dados, tipo):
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def _arquivo(self, caminho):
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
