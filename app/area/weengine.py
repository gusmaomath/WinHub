"""Camadas do Wallpaper Engine: liga e desliga (chuva, luz...) e troca as cores do papel em uso.

Lê o que o autor do papel expôs no project.json e manda as mudanças pela linha de comando oficial
do Wallpaper Engine. Nada dos arquivos dele é alterado por aqui.
"""
import html
import json
import re
import subprocess
from pathlib import Path

from area import biblioteca

NOMES = {"rain": "Chuva", "light": "Luz", "colorlight": "Cor da luz", "blur": "Desfoque", "camerashake": "Câmera tremendo",
         "musicplayer": "Tocador de música", "clock": "Relógio", "daydatefr": "Dia e data", "schemecolor": "Cor do tema",
         "rate": "Velocidade", "volume": "Volume", "cameraparallax": "Câmera segue o mouse", "raincolor": "Cor da chuva",
         "snow": "Neve", "particles": "Partículas"}


def _pasta():
    steam = biblioteca._steam()
    pasta = steam and steam / "steamapps/common/wallpaper_engine"
    return pasta if pasta and (pasta / "config.json").is_file() else None


def _motor():
    """O Wallpaper Engine que está aberto: o comando tem de ir pelo mesmo programa (32 ou 64 bits)."""
    lista = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="ignore",
                           timeout=15, creationflags=0x08000000).stdout.lower()
    return next((n for n in ("wallpaper32.exe", "wallpaper64.exe") if f'"{n}"' in lista), None)


def _ler(arquivo):
    return json.loads(Path(arquivo).read_text(encoding="utf-8-sig"))


def _usuario():
    pasta = _pasta()
    if not pasta:
        return None
    return next((v for v in _ler(pasta / "config.json").values() if isinstance(v, dict) and "general" in v), None)


def _tipo(definicao):
    tipo = str(definicao.get("type", "")).lower()
    return tipo if tipo in ("bool", "color", "slider", "combo") else ""


def _rotulo(chave, definicao):
    if chave in NOMES:
        return NOMES[chave]
    texto = html.unescape(re.sub(r"<[^>]*>", " ", str(definicao.get("text", "")))).strip()
    return texto[:40] if texto and not texto.startswith("ui_") else chave[:40]


def indice(monitores, ident):
    """O Wallpaper Engine numera as telas da esquerda para a direita, não como o Windows."""
    ordem = sorted(monitores, key=lambda m: (m["x"], m["y"]))
    return next((n for n, m in enumerate(ordem) if m["id"] == ident), 0)


def telas(total):
    """O que cada tela do Wallpaper Engine está mostrando e o que dá para mudar. `total`: nº de monitores."""
    usuario = _usuario()
    if not usuario:
        return []
    escolhidos = usuario["general"].get("wallpaperconfig", {}).get("selectedwallpapers", {})
    saida = []
    for n in range(total):
        arquivo = (escolhidos.get(f"Monitor{n}") or {}).get("file", "")
        if not arquivo:
            continue
        try:
            projeto = _ler(Path(arquivo).parent / "project.json")
        except (OSError, ValueError):
            continue
        salvos = (usuario.get("wproperties", {}).get(arquivo) or {}).get(f"Monitor{n}", {})
        props = []
        definicoes = projeto.get("general", {}).get("properties", {})
        for chave, d in sorted(definicoes.items(), key=lambda x: x[1].get("order", x[1].get("index", 0))):
            tipo = _tipo(d)
            if not tipo or not re.fullmatch(r"[A-Za-z0-9_]{1,60}", chave):
                continue
            p = {"chave": chave, "nome": _rotulo(chave, d), "tipo": tipo, "valor": salvos.get(chave, d.get("value")),
                 "padrao": d.get("value")}
            if tipo == "slider":
                p.update(min=d.get("min", 0), max=d.get("max", 100), fracao=bool(d.get("fraction")))
            if tipo == "combo":
                p["opcoes"] = [[str(o.get("value")), str(o.get("label"))[:40]] for o in d.get("options", [])]
            props.append(p)
        previa = Path(arquivo).parent / str(projeto.get("preview", ""))
        saida.append({"numero": n, "nome": str(projeto.get("title", ""))[:80], "arquivo": arquivo, "props": props,
                      "previa": str(previa) if previa.is_file() else ""})
    return saida


def validar(p, valor):
    """Só valores do tipo que o papel declarou chegam à linha de comando."""
    if p["tipo"] == "bool":
        return bool(valor)
    if p["tipo"] == "slider":
        v = min(float(p["max"]), max(float(p["min"]), float(valor)))
        return round(v, 3) if p["fracao"] else int(round(v))
    if p["tipo"] == "combo":
        if str(valor) not in [o[0] for o in p["opcoes"]]:
            raise ValueError("opção inválida")
        return str(valor)
    partes = [min(1.0, max(0.0, float(x))) for x in str(valor).split()]
    if len(partes) != 3:
        raise ValueError("cor inválida")
    return " ".join(f"{x:.5f}" for x in partes)


def aplicar(numero, mudancas, total):
    """Muda uma ou mais propriedades do papel de uma tela."""
    tela = next((t for t in telas(total) if t["numero"] == numero), None)
    pasta = _pasta()
    if not tela or not pasta:
        raise ValueError("o Wallpaper Engine não está com papel nesta tela")
    conhecidas = {p["chave"]: p for p in tela["props"]}
    limpo = {k: validar(conhecidas[k], v) for k, v in mudancas.items() if k in conhecidas}
    if not limpo:
        return
    # o formato RAW~(...)~END precisa ir sem o escape automático de argumentos; chaves e valores já foram conferidos
    dados = json.dumps(limpo, separators=(",", ":"))
    motor = _motor()
    if not motor:
        raise ValueError("abra o Wallpaper Engine para mudar as camadas")
    exe = pasta / motor
    subprocess.run(f'"{exe}" -control applyProperties -properties RAW~({dados})~END -monitor {int(numero)}',
                   timeout=15, creationflags=0x08000000)
