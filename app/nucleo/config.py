"""Ajustes em dados/config.json. Versões antigas são convertidas e guardadas em config.json.bak."""
import copy
import json
import os
import shutil
import sys
import threading
import uuid
from pathlib import Path

from nucleo.caminhos import BASE

DADOS = Path(os.environ.get("WINHUB_DADOS") or BASE / "dados")  # a variável serve para testar ao lado do instalado
ARQUIVO = DADOS / "config.json"
ESQUEMA = 2

TELA = {"fundo": None, "encaixe": "cover", "zoom": 1.0, "px": 50, "py": 50, "elementos": [], "efeitos": []}
_ESTADO = {"opacidade": 100, "cor": "#000000", "forca": 0, "raio": 0, "margem_x": 0, "margem_y": 0}
BARRA = {"ligado": False, "transparente": False, "passar": 0, "area": dict(_ESTADO), "janela": dict(_ESTADO)}
BUSCA = {"tema": "vidro", "transparente": False, "cor2": "#ff5b35", "cor": "#070a1c", "opacidade": 55, "texto_cor": "#ffffff", "destaque": "#00a799",
         "raio": 22, "desfoque": 14, "refracao": 40, "fonte": "Segoe UI", "letra": 20, "largura": 640,
         "resultados": 7, "monitor": "", "pos_x": 50, "pos_y": 25, "icones": True, "dica": "Programa, arquivo, conta ou busca"}


def _estilo(cor, opacidade, texto="#ffffff", transparente=False):
    return {"cor": cor, "opacidade": opacidade, "texto_cor": texto, "transparente": transparente}


# de onde cada aparência da busca parte; depois cor, opacidade e fundo são livres
ESTILOS_BUSCA = {
    "vidro": _estilo("#070a1c", 55), "cristal": _estilo("#070a1c", 17), "fosco": _estilo("#070a1c", 55),
    "escuro": _estilo("#111633", 100, "#f3f1eb"), "claro": _estilo("#ffffff", 100, "#07091a"),
    "solido": _estilo("#070a1c", 100, "#f3f1eb"), "gradiente": _estilo("#00a799", 92),
    "contorno": _estilo("#070a1c", 35), "neon": _estilo("#070a1c", 82), "linha": _estilo("#070a1c", 70),
    "nenhum": _estilo("#070a1c", 60, transparente=True)}
# fundos animados que vêm com o programa (desenhados na própria cena, sem arquivo)
INCLUIDOS = [{"id": "inc_" + c, "nome": n, "tipo": "animado", "arquivo": c, "ajustes": {}, "camadas": []}
             for c, n in (("molhada", "Areia negra"), ("areia", "Dunas"), ("aurora", "Aurora"), ("ondas", "Ondas"),
                          ("estrelas", "Céu estrelado"), ("bolhas", "Luzes suaves"), ("horizonte", "Horizonte neon"),
                          ("particulas", "Partículas"), ("bandeira", "Bandeira"), ("helice", "Hélice"), ("tunel", "Túnel"))]
# sem fundo próprio: o que já estiver na área de trabalho continua aparecendo, e o WinHub só desenha por cima
INCLUIDOS.insert(0, {"id": "inc_transparente", "nome": "Só os widgets", "tipo": "aovivo", "arquivo": "",
                     "ajustes": {}, "camadas": []})


def padrao():
    return {"esquema": ESQUEMA, "idioma": "auto", "biblioteca": [], "grupos": [], "grupo_de": {}, "telas": {}, "pausar": True, "atalho": "ctrl+shift+space",
            "autoatualizar": True, "travar_widgets": False, "cidade": None, "tema": "sistema", "cor_destaque": "",
            "ignorar_tela_cheia": False,
            "midia": {"ligado": False, "monitor": "", "x": None, "y": None},
            "barra": copy.deepcopy(BARRA), "busca": dict(BUSCA)}


def novo_id():
    return uuid.uuid4().hex[:10]


def converter(antigo, telas_do_windows):
    """Leva os ajustes da 1.x para o formato atual sem perder papéis de parede nem widgets."""
    novo = padrao()
    for chave in ("pausar", "atalho", "autoatualizar", "travar_widgets"):
        if chave in antigo:
            novo[chave] = antigo[chave]
    for monitor, arquivo in (antigo.get("papel") or {}).items():
        sufixo = Path(arquivo).suffix.lower()
        tipo = ("video" if sufixo in (".mp4", ".webm", ".m4v", ".ogv")
                else "web" if sufixo in (".html", ".htm") else "imagem")
        item = next((i for i in novo["biblioteca"] if i["arquivo"] == arquivo), None)
        if not item:
            item = {"id": novo_id(), "nome": Path(arquivo).stem, "tipo": tipo, "arquivo": arquivo,
                    "ajustes": {}, "camadas": []}
            novo["biblioteca"].append(item)
        novo["telas"].setdefault(monitor, {**TELA, "elementos": []})["fundo"] = item["id"]
    widgets = antigo.get("widgets") or {}
    principal = telas_do_windows[0] if telas_do_windows else None
    for ordem, nome in enumerate(("relogio", "sistema")):
        w = widgets.get(nome) or {}
        if not w.get("ligado") or not principal:
            continue
        m = next((t for t in telas_do_windows if t["id"] == w.get("monitor")), principal)
        x = (w["x"] + 130) / m["largura"] * 100 if "x" in w else 88
        y = (w["y"] + 60) / m["altura"] * 100 if "y" in w else 9 + ordem * 13
        novo["telas"].setdefault(m["id"], {**TELA, "elementos": []})["elementos"].append(
            {"id": novo_id(), "tipo": nome, "x": round(x, 2), "y": round(y, 2), "tamanho": 6 if nome == "relogio" else 2,
             "fonte": "Segoe UI", "cor": "#ffffff", "opacidade": 1, "cartao": True, "data": True})
    m = widgets.get("midia") or {}
    novo["midia"].update({k: m[k] for k in ("ligado", "monitor", "x", "y") if k in m})
    return novo


class Config:
    def __init__(self, telas_do_windows=()):
        DADOS.mkdir(parents=True, exist_ok=True)
        self.trava = threading.RLock()
        self.dados = padrao()
        try:
            lido = json.loads(ARQUIVO.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if lido.get("esquema") != ESQUEMA:
            shutil.copyfile(ARQUIVO, ARQUIVO.with_suffix(".json.bak"))
            self.dados = converter(lido, list(telas_do_windows))
            self.salvar()
        else:
            self.dados.update(lido)
            # cores que eram o padrão antigo (ninguém as escolheu) passam para a paleta nova
            busca = self.dados.get("busca") or {}
            for chave, velha in (("destaque", "#6e8bff"), ("cor", "#141826")):
                if busca.get(chave) == velha:
                    busca[chave] = BUSCA[chave]
            for tela in self.dados.get("telas", {}).values():
                if tela.get("fundo") == "inc_we":  # nome antigo do fundo "Só os widgets"
                    tela["fundo"] = "inc_transparente"
            self.dados.pop("we", None)
            # até a 2.0.12 a busca só escolhia a altura, entre três
            if busca and "pos_y" not in busca:
                busca["pos_y"] = {"alto": 25, "centro": 50, "baixo": 80}.get(busca.pop("posicao", ""), 25)
            # antes da 2.0.5 só o vidro usava a cor e a opacidade salvas
            if busca.get("tema") and "transparente" not in busca:
                tema = busca["tema"]
                busca.update(ESTILOS_BUSCA[tema] if tema in ESTILOS_BUSCA and tema != "vidro" else {"transparente": False})

    def tela(self, monitor):
        return self.dados["telas"].setdefault(monitor, {**TELA, "elementos": []})

    def item(self, ident):
        achado = next((i for i in self.dados["biblioteca"] if i["id"] == ident), None)
        if achado:
            return achado
        achado = next((i for i in INCLUIDOS if i["id"] == ident), None)
        if not achado:
            return None
        opcoes = self.dados.get("opcoes_incluidos", {}).get(ident)  # o que a pessoa mudou num fundo que vem pronto
        return {**achado, "ajustes": {"opcoes": opcoes}} if opcoes else achado

    def salvar(self):
        with self.trava:
            novo = ARQUIVO.with_suffix(".novo")
            novo.write_text(json.dumps(self.dados, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(novo, ARQUIVO)
