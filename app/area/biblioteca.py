"""Biblioteca de papéis de parede e fontes: o que você importa é copiado para a pasta dados."""
import os
import shutil
import sys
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


def fontes_incluidas():
    """Fontes abertas (SIL OFL) que vêm dentro do programa."""
    base = PASTA_FONTES
    return sorted(p.name for p in base.glob("*.ttf"))
