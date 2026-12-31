"""Uma janela por monitor, atrás dos ícones, mostrando a cena: fundo, filtros e widgets."""
import json
import os
import threading
import winreg
from pathlib import Path

import webview
from PIL import Image

from area import biblioteca
from nucleo import config
from informacoes import dados_vivos
from area import desktop
from nucleo import midia

FUNDO_DO_WINDOWS = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Themes/TranscodedWallpaper"


def _estendido():
    """O Windows pode esticar uma imagem só por todos os monitores (modo "Estender")."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop") as k:
            return winreg.QueryValueEx(k, "WallpaperStyle")[0] == "22"
    except OSError:
        return False


def fundo_windows(monitor):
    """Endereço da parte do papel de parede do Windows que aparece neste monitor, ou ""."""
    try:
        quando = int(FUNDO_DO_WINDOWS.stat().st_mtime)
        telas = desktop.monitores()
        numero, m = next((n, t) for n, t in enumerate(telas) if t["id"] == monitor)
        arquivo, ident = FUNDO_DO_WINDOWS, "windows"
        if _estendido():
            x0, y0 = min(t["x"] for t in telas), min(t["y"] for t in telas)
            total = (max(t["x"] + t["largura"] for t in telas) - x0, max(t["y"] + t["altura"] for t in telas) - y0)
            with Image.open(FUNDO_DO_WINDOWS) as imagem:
                if imagem.size == total:
                    ident = f"windows{numero}_{quando}"
                    arquivo = config.DADOS / f"{ident}.jpg"
                    if not arquivo.is_file():
                        for velho in config.DADOS.glob(f"windows{numero}_*.jpg"):
                            velho.unlink()
                        x, y = m["x"] - x0, m["y"] - y0
                        imagem.convert("RGB").crop((x, y, x + m["largura"], y + m["altura"])).save(arquivo, quality=92)
        midia._arquivos[ident + ".jpg"] = arquivo
        return f"{midia.BASE}/lib/{ident}.jpg?{quando}"
    except (OSError, StopIteration) as erro:
        print(f"fundo do Windows: {erro}", flush=True)
        return ""


class Papel:
    def __init__(self, cfg):
        self.config = cfg
        self.janelas = {}  # id do monitor -> {"janela", "hwnd", "pausado", "cena"}
        self.trava = threading.RLock()
        self.parar_vigia = threading.Event()
        self.pendente = False
        midia.fornecer.update(dados=lambda querem: dados_vivos.ler(cfg.dados["cidade"], querem, self._cotacoes(), self._itens()),
                              cena=self._cena_por_numero, fontes=biblioteca.pasta("fontes"))

    # ---------- cena ----------

    def _cotacoes(self):
        """Códigos que os widgets de mercado salvos pedem (a página não escolhe o que consultar)."""
        return sorted({c for t in list(self.config.dados["telas"].values()) for e in t["elementos"]
                       if e["tipo"] == "mercado" for c in e.get("ativos", [])})

    def _itens(self):
        """Métricas que os widgets de computador salvos pedem."""
        return {i for t in list(self.config.dados["telas"].values()) for e in t["elementos"]
                if e["tipo"] == "sistema" for i in e.get("itens", [])}

    def fundo(self, ident):
        """Descrição de um item da biblioteca com o endereço do arquivo, ou None."""
        item = self.config.item(ident) if ident else None
        if item and item["tipo"] in ("animado", "aovivo"):
            url = item["arquivo"]
        elif item and Path(item["arquivo"]).is_file():
            url = midia.publicar(item["id"], item["arquivo"])
        else:
            return None
        return {"tipo": item["tipo"], "url": url,
                "ajustes": item["ajustes"], "camadas": [self.elemento(e) for e in item["camadas"]]}

    def elemento(self, e):
        if e["tipo"] == "imagem" and Path(e.get("arquivo", "")).is_file():
            return {**e, "url": midia.publicar("c" + e["id"], e["arquivo"])}
        return e

    def cena(self, monitor):
        tela = self.config.tela(monitor)
        fundo = self.fundo(tela["fundo"])
        if not fundo:  # só widgets: mantém o papel de parede que o Windows mostra
            url = fundo_windows(monitor)
            if url:
                fundo = {"tipo": "imagem", "url": url, "ajustes": {}, "camadas": []}
        return {**{k: tela[k] for k in ("encaixe", "zoom", "px", "py")}, "fundo": fundo,
                "elementos": [self.elemento(e) for e in tela["elementos"]], "efeitos": tela.get("efeitos", [])}

    def _cena_por_numero(self, numero):
        for n, m in enumerate(desktop.monitores()):
            if str(n) == numero:
                return self.cena(m["id"])
        return {}

    def precisa(self, monitor):
        tela = self.config.dados["telas"].get(monitor)
        if not tela:
            return False
        fundo = self.fundo(tela["fundo"])
        return bool((fundo and fundo["tipo"] != "aovivo") or tela["elementos"]
                    or any(e["ligado"] for e in tela.get("efeitos", [])))

    def aovivo(self, monitor):
        fundo = self.fundo(self.config.tela(monitor)["fundo"])
        return bool(fundo and fundo["tipo"] == "aovivo")

    # ---------- janelas ----------

    def iniciar(self):
        self.pendente = True  # a vigia tenta de novo até conseguir aplicar
        threading.Thread(target=self._vigiar, daemon=True).start()

    def aplicar(self):
        """Cria ou fecha janelas conforme o necessário; as que ficam só recebem a cena nova, sem piscar."""
        if self.parar_vigia.is_set():
            return
        with self.trava:
            self.pendente = True
            telas = desktop.monitores()
            for monitor in list(self.janelas):
                item = self.janelas[monitor]
                if (monitor not in [m["id"] for m in telas] or not self.precisa(monitor)
                        or not desktop.existe(item["hwnd"]) or item["aovivo"] != self.aovivo(monitor)):
                    self._fechar(monitor)
            fundo = None
            for numero, m in enumerate(telas):
                if not self.precisa(m["id"]):
                    continue
                item = self.janelas.get(m["id"])
                if item:
                    item["janela"].evaluate_js(f"window.aplicar && aplicar({json.dumps(self.cena(m['id']))})")
                    fundo = fundo or desktop.camada()
                    desktop.prender(item["hwnd"], fundo, m)
                    continue
                fundo = fundo or desktop.camada()
                if not fundo:
                    raise OSError("não achei a camada atrás dos ícones")
                aovivo = self.aovivo(m["id"])  # janela transparente: o que está atrás continua aparecendo
                janela = webview.create_window(f"WinHub papel {numero}", f"{midia.BASE}/cena/cena.html?tela={numero}",
                                               x=-32000, y=-32000, width=400, height=300, frameless=True,
                                               easy_drag=False, focus=False, background_color="#000000",
                                               transparent=aovivo)
                if not janela.events.shown.wait(15):
                    raise OSError("a janela do papel de parede não abriu")
                hwnd = janela.native.Handle.ToInt64()
                desktop.prender(hwnd, fundo, m)
                self.janelas[m["id"]] = {"janela": janela, "hwnd": hwnd, "pausado": False, "aovivo": aovivo}
                janela.events.loaded += lambda i=self.janelas[m["id"]]: i.update(pausado=False)
            self.pendente = False

    def parar(self):
        self.parar_vigia.set()
        with self.trava:
            for monitor in list(self.janelas):
                self._fechar(monitor)

    def _fechar(self, monitor):
        # sem a nossa janela, o papel de parede que existia antes volta a aparecer
        item = self.janelas.pop(monitor)
        try:
            item["janela"].destroy()
        except Exception as erro:  # a janela pode já ter sumido junto com o Explorer
            print(f"papel: {erro}", flush=True)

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
                        if pausar != item["pausado"]:
                            item["janela"].evaluate_js(f"window.pausar && pausar({json.dumps(pausar)})")
                            item["pausado"] = pausar
            except Exception as erro:  # um defeito aqui não derruba o resto do programa
                print(f"papel: {erro}", flush=True)
