"""Biblioteca de papéis de parede e fontes: o que você importa é copiado para a pasta dados."""
import json
import os
import shutil
import sys
import winreg
from pathlib import Path

from nucleo import config
from nucleo.caminhos import PASTA_FONTES

VIDEOS = {".mp4", ".webm", ".m4v", ".ogv"}
IMAGENS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".avif"}
PAGINAS = {".html", ".htm"}
FONTES = {".ttf", ".otf", ".woff", ".woff2"}


def tipo_de(arquivo):
    fim = Path(arquivo).suffix.lower()
    return "video" if fim in VIDEOS else "imagem" if fim in IMAGENS else "web" if fim in PAGINAS else None


def pasta(nome):
    p = config.DADOS / nome
    p.mkdir(parents=True, exist_ok=True)
    return p


def importar(cfg, arquivos):
    """Devolve (itens novos, nomes recusados). Fontes vão para a lista de fontes."""
    novos, recusados = [], []
    for caminho in map(Path, arquivos):
        sufixo = caminho.suffix.lower()
        if not caminho.is_file():
            recusados.append(caminho.name)
        elif sufixo in FONTES:
            shutil.copyfile(caminho, pasta("fontes") / caminho.name)
        elif sufixo in VIDEOS | IMAGENS:
            ident = config.novo_id()
            destino = pasta("biblioteca") / (ident + sufixo)
            shutil.copyfile(caminho, destino)
            item = {"id": ident, "nome": caminho.stem, "tipo": tipo_de(caminho), "arquivo": str(destino),
                    "ajustes": {}, "camadas": []}
            cfg.dados["biblioteca"].append(item)
            novos.append(item)
        else:
            recusados.append(caminho.name)
    cfg.salvar()
    return novos, recusados


def excluir(cfg, ident):
    item = cfg.item(ident)
    if not item:
        return
    cfg.dados["biblioteca"].remove(item)
    for tela in cfg.dados["telas"].values():
        if tela["fundo"] == ident:
            tela["fundo"] = None
    arquivo = Path(item["arquivo"])
    # só apaga o arquivo que o próprio programa copiou e que nenhum outro item usa
    if arquivo.parent == pasta("biblioteca") and not any(i["arquivo"] == item["arquivo"] for i in cfg.dados["biblioteca"]):
        try:
            os.remove(arquivo)
        except OSError:
            pass
    cfg.salvar()


def fontes_importadas():
    return sorted(p.name for p in pasta("fontes").iterdir() if p.suffix.lower() in FONTES)


def fontes_do_windows():
    from System.Drawing.Text import InstalledFontCollection  # o .NET já vem carregado pelo pywebview
    return sorted({f.Name for f in InstalledFontCollection().Families})


def _steam():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            return Path(winreg.QueryValueEx(k, "SteamPath")[0])
    except OSError:
        return None


def do_wallpaper_engine():
    """Vídeos e páginas já baixados pelo Wallpaper Engine (só leitura). Devolve (itens, nº de cenas)."""
    steam, itens, cenas = _steam(), [], 0
    if not steam:
        return itens, cenas
    apps = steam / "steamapps"
    for raiz in (apps / "workshop/content/431960", apps / "common/wallpaper_engine/projects/myprojects"):
        for projeto in raiz.glob("*/project.json"):
            try:
                dados = json.loads(projeto.read_text(encoding="utf-8-sig"))
                arquivo = projeto.parent / str(dados.get("file", ""))
                tipo = str(dados.get("type", "")).lower()
                previa = projeto.parent / str(dados.get("preview", ""))
            except (OSError, ValueError, AttributeError):
                continue
            if tipo == "scene":
                cenas += 1
            elif tipo in ("video", "web") and arquivo.is_file() and tipo_de(arquivo):
                itens.append({"nome": str(dados.get("title") or projeto.parent.name), "tipo": tipo,
                              "arquivo": str(arquivo), "previa": str(previa) if previa.is_file() else ""})
    return sorted(itens, key=lambda i: i["nome"].lower()), cenas


def fontes_incluidas():
    """Fontes abertas (SIL OFL) que vêm dentro do programa."""
    base = PASTA_FONTES
    return sorted(p.name for p in base.glob("*.ttf"))


def fontes_do_rainmeter():
    """Fontes das skins do Rainmeter desta pessoa (ficam só neste computador)."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            documentos = os.path.expandvars(winreg.QueryValueEx(k, "Personal")[0])
    except OSError:
        return []
    return [p for p in Path(documentos, "Rainmeter", "Skins").rglob("*") if p.suffix.lower() in FONTES]
