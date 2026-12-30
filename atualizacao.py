"""Atualização pelos releases do GitHub.

versao.json diz a versão e o repositório; a montagem do release preenche os dois.
"""
import hashlib
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

PASTA = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
INSTALADOR = "WinHub-Instalar.exe"
_cache = {"quando": 0.0, "release": None, "motivo": ""}


def versao():
    try:
        dados = json.loads((PASTA / "versao.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        dados = {}
    return str(dados.get("versao", "0.0.0")), str(dados.get("repo", ""))


def numeros(texto):
    try:
        return tuple(int(p) for p in texto.lstrip("vV").split("."))
    except ValueError:
        return ()


def _pedir(url, prazo=15):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "WinHub"}), timeout=prazo)


def _motivo(erro):
    cabecalhos = getattr(erro, "headers", None)
    if getattr(erro, "code", 0) in (403, 429) and cabecalhos and cabecalhos.get("X-RateLimit-Remaining") == "0":
        volta = time.strftime("%H:%M", time.localtime(int(cabecalhos.get("X-RateLimit-Reset", time.time()))))
        return f"O GitHub limitou as consultas desta internet. Tente de novo depois das {volta}."
    return "Não consegui falar com o GitHub. Confira a internet e tente de novo."


def ultimo_release(repo, agora=False):
    if agora or time.time() - _cache["quando"] > 3600:  # sozinho, no máximo uma consulta por hora
        _cache["quando"] = time.time()
        try:
            with _pedir(f"https://api.github.com/repos/{repo}/releases/latest") as r:
                _cache["release"] = json.loads(r.read(2_000_000))
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as erro:
            _cache.update(release=None, motivo=_motivo(erro))
    return _cache["release"]


def situacao(agora=False):
    atual, repo = versao()
    release = ultimo_release(repo, agora) if repo else None
    nova = str(release.get("tag_name", "")) if release else ""
    return {"consultou": release is not None, "atual": atual, "motivo": _cache["motivo"],
            "nova": nova.lstrip("vV") if numeros(nova) > numeros(atual) else ""}


_instalando = threading.Lock()  # a busca automática e o botão podem pedir ao mesmo tempo


def instalar(abrir):
    """Baixa e entrega o instalador a `abrir`. Devolve False se outra atualização já está em andamento."""
    if not _instalando.acquire(blocking=False):
        return False
    try:
        abrir(baixar())  # deu certo: fica travado, o programa vai fechar
    except BaseException:
        _instalando.release()
        raise
    return True


def baixar():
    """Baixa o instalador do release novo e confere o SHA-256 informado pelo GitHub."""
    if not situacao()["nova"]:
        raise ValueError("não há versão nova")
    repo = versao()[1]
    arquivo = next((a for a in ultimo_release(repo).get("assets", []) if a.get("name") == INSTALADOR), None)
    if not arquivo:
        raise ValueError("o release não tem o instalador")
    url, digest = str(arquivo.get("browser_download_url", "")), str(arquivo.get("digest") or "")
    if not url.startswith(f"https://github.com/{repo}/releases/download/") or not digest.startswith("sha256:"):
        raise ValueError("não consegui conferir o arquivo; baixe pela página do release")
    destino = Path(tempfile.mkdtemp(prefix="winhub-")) / INSTALADOR
    soma, total = hashlib.sha256(), 0
    with _pedir(url, 60) as r, destino.open("wb") as f:
        while bloco := r.read(1 << 20):
            total += len(bloco)
            if total > 500_000_000:
                raise ValueError("arquivo grande demais")
            soma.update(bloco)
            f.write(bloco)
    if soma.hexdigest() != digest[7:].lower():
        os.remove(destino)
        raise ValueError("o arquivo baixado não confere; tente de novo")
    return destino
