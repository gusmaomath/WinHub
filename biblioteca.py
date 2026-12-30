"""Acha os vídeos e páginas que você já baixou pelo Wallpaper Engine (só leitura)."""
import json
import winreg
from pathlib import Path

import papel


def _steam():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            return Path(winreg.QueryValueEx(k, "SteamPath")[0])
    except OSError:
        return None


def listar():
    """Devolve (itens utilizáveis, quantos são cenas que este programa não abre)."""
    steam = _steam()
    itens, cenas = [], 0
    if not steam:
        return itens, cenas
    apps = steam / "steamapps"
    for raiz in (apps / "workshop/content/431960", apps / "common/wallpaper_engine/projects/myprojects"):
        for projeto in raiz.glob("*/project.json"):
            try:
                dados = json.loads(projeto.read_text(encoding="utf-8-sig"))
                arquivo = projeto.parent / str(dados.get("file", ""))
                tipo = str(dados.get("type", "")).lower()
            except (OSError, ValueError, AttributeError):
                continue
            if tipo == "scene":
                cenas += 1
            elif tipo in ("video", "web") and arquivo.is_file() and papel.tipo_de(arquivo):
                itens.append({"titulo": str(dados.get("title") or projeto.parent.name), "tipo": tipo,
                              "arquivo": str(arquivo)})
    return sorted(itens, key=lambda i: i["titulo"].lower()), cenas
