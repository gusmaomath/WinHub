"""Módulo de papel de parede: uma janela por monitor, atrás dos ícones."""
import json
import threading
from pathlib import Path

import webview

import desktop
import midia

VIDEOS = {".mp4", ".webm", ".m4v", ".ogv"}
IMAGENS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".avif"}
PAGINAS = {".html", ".htm"}


def tipo_de(arquivo):
    fim = Path(arquivo).suffix.lower()
    return "video" if fim in VIDEOS else "imagem" if fim in IMAGENS else "web" if fim in PAGINAS else None


class Papel:
    def __init__(self, config):
        self.config = config
        self.janelas = {}  # id do monitor -> {"janela", "hwnd", "tipo", "pausado"}
        self.trava = threading.RLock()
        self.parar_vigia = threading.Event()

    def iniciar(self):
        self.pendente = True  # a vigia tenta de novo até conseguir aplicar
        threading.Thread(target=self._vigiar, daemon=True).start()

    def aplicar(self):
        """Recria as janelas conforme a escolha de cada monitor."""
        with self.trava:
            self.pendente = True
            self._fechar()
            fundo = None
            for numero, m in enumerate(desktop.monitores()):
                arquivo = self.config.dados["papel"].get(m["id"])
                if not arquivo or not Path(arquivo).is_file() or not tipo_de(arquivo):
                    continue
                fundo = fundo or desktop.camada()
                if not fundo:
                    raise OSError("não achei a camada atrás dos ícones")
                midia.publicar(numero, tipo_de(arquivo), arquivo)
                janela = webview.create_window(f"WinHub papel {numero}", midia.endereco(numero), x=-32000, y=-32000,
                                               width=400, height=300, frameless=True, easy_drag=False, focus=False,
                                               background_color="#000000")
                if not janela.events.shown.wait(15):
                    raise OSError("a janela do papel de parede não abriu")
                hwnd = janela.native.Handle.ToInt64()
                desktop.prender(hwnd, fundo, m)
                self.janelas[m["id"]] = {"janela": janela, "hwnd": hwnd, "tipo": tipo_de(arquivo), "pausado": False}
            self.pendente = False

    def parar(self):
        self.parar_vigia.set()
        with self.trava:
            self._fechar()

    def _fechar(self):
        # sem as nossas janelas, o papel de parede que existia antes volta a aparecer
        for item in self.janelas.values():
            try:
                item["janela"].destroy()
            except Exception as erro:  # a janela pode já ter sumido junto com o Explorer
                print(f"papel: {erro}", flush=True)
        self.janelas.clear()

    def _vigiar(self):
        telas = desktop.monitores()
        while not self.parar_vigia.wait(1):
            try:
                with self.trava:
                    agora = desktop.monitores()
                    sumiu = any(not desktop.existe(i["hwnd"]) for i in self.janelas.values())
                    if self.pendente or agora != telas or sumiu:  # monitor mudou ou o Explorer reiniciou
                        telas = agora
                        self.aplicar()
                        continue
                    cobertos = desktop.monitores_cobertos() if self.config.dados["pausar"] else set()
                    for monitor, item in self.janelas.items():
                        pausar = monitor in cobertos
                        if pausar != item["pausado"] and item["tipo"] == "video":
                            item["janela"].evaluate_js(f"window.pausar({json.dumps(pausar)})")
                            item["pausado"] = pausar
            except Exception as erro:  # um defeito aqui não derruba o resto do programa
                print(f"papel: {erro}", flush=True)
