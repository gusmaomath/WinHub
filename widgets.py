"""Módulo de widgets: cartões presos à área de trabalho, abaixo de todas as janelas."""
import ctypes
import sys
import threading
import time
from ctypes import wintypes as w
from pathlib import Path

import webview

import desktop
import metricas
import musica

PAGINA = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "widget.html"
# nome -> (título na tela de ajustes, largura, altura)
TIPOS = {"relogio": ("Relógio", 260, 110), "sistema": ("CPU e memória", 260, 120), "midia": ("Mídia", 340, 120)}

_u = ctypes.WinDLL("user32")
_u.GetCursorPos.argtypes = [ctypes.POINTER(w.POINT)]
_u.GetAsyncKeyState.restype = ctypes.c_short
_u.MonitorFromPoint.restype, _u.MonitorFromPoint.argtypes = w.HMONITOR, [w.POINT, w.DWORD]
_dwm = ctypes.WinDLL("dwmapi")
_dwm.DwmSetWindowAttribute.argtypes = [w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD]
_shcore = ctypes.WinDLL("shcore")
_shcore.GetDpiForMonitor.argtypes = [w.HMONITOR, ctypes.c_int, ctypes.POINTER(w.UINT), ctypes.POINTER(w.UINT)]

NO_FUNDO = w.HWND(1)  # HWND_BOTTOM


def _escala(monitor):
    ponto = w.POINT(monitor["x"] + 1, monitor["y"] + 1)
    dpi, outro = w.UINT(96), w.UINT()
    _shcore.GetDpiForMonitor(_u.MonitorFromPoint(ponto, 2), 0, ctypes.byref(dpi), ctypes.byref(outro))
    return dpi.value / 96


class Api:
    """O que um cartão pode pedir."""

    def __init__(self, modulo, nome):
        self._modulo, self._nome = modulo, nome

    def tipo(self):
        return self._nome

    def sistema(self):
        return self._modulo.medidor.ler()

    def midia(self):
        return musica.estado()

    def comandar(self, acao):
        musica.comandar(str(acao))

    def arrastar(self):
        self._modulo.arrastar(self._nome)


class Widgets:
    def __init__(self, config):
        self.config = config
        self.medidor = metricas.Medidor()
        self.janelas = {}  # nome -> (janela, hwnd)
        self.trava = threading.RLock()
        self.saindo = threading.Event()
        self.pronto = False

    def iniciar(self):
        self.pronto = True
        self.aplicar()
        threading.Thread(target=self._vigiar, daemon=True).start()

    def parar(self):
        self.saindo.set()
        with self.trava:
            for nome in list(self.janelas):
                self._fechar(nome)

    def aplicar(self):
        """Abre os widgets ligados e fecha os desligados."""
        if not self.pronto or self.saindo.is_set():
            return
        with self.trava:
            for ordem, nome in enumerate(TIPOS):
                ligado = self.config.dados["widgets"].get(nome, {}).get("ligado")
                aberto = nome in self.janelas and desktop.existe(self.janelas[nome][1])
                if ligado and not aberto:
                    self._fechar(nome)
                    self._abrir(nome, ordem)
                elif not ligado:
                    self._fechar(nome)

    def _abrir(self, nome, ordem):
        titulo, largura, altura = TIPOS[nome]
        em_foco = desktop.u.GetForegroundWindow()
        janela = webview.create_window(f"WinHub {titulo}", str(PAGINA), js_api=Api(self, nome), x=-32000, y=-32000,
                                       width=largura, height=altura, min_size=(100, 60), frameless=True,
                                       easy_drag=False, focus=False, background_color="#14171e")
        if not janela.events.shown.wait(15):
            raise OSError(f"o widget {titulo} não abriu")
        hwnd = janela.native.Handle.ToInt64()
        ex = desktop.u.GetWindowLongPtrW(hwnd, -20)
        # sem botão na barra de tarefas e sem pegar o foco ao clicar
        desktop.u.SetWindowLongPtrW(hwnd, -20, (ex & ~0x00040000) | 0x08000000 | 0x00000080)
        # o Progman como dono mantém o cartão visível com Win+D
        desktop.u.SetWindowLongPtrW(hwnd, -8, desktop.u.FindWindowW("Progman", None))
        redondo = ctypes.c_int(2)
        _dwm.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(redondo), ctypes.sizeof(redondo))
        self.janelas[nome] = (janela, hwnd)
        self._posicionar(nome, ordem)
        if em_foco:  # a janela nova toma o foco ao ser criada; devolve a quem estava
            _u.SetForegroundWindow(w.HWND(em_foco))

    def _fechar(self, nome):
        item = self.janelas.pop(nome, None)
        if item:
            try:
                item[0].destroy()
            except Exception as erro:  # pode ter sumido junto com o Explorer
                print(f"widgets: {erro}", flush=True)

    def _posicionar(self, nome, ordem):
        telas = desktop.monitores()
        salvo = self.config.dados["widgets"].get(nome, {})
        m = next((t for t in telas if t["id"] == salvo.get("monitor")), telas[0])
        e = _escala(m)
        largura, altura = round(TIPOS[nome][1] * e), round(TIPOS[nome][2] * e)
        # sem posição salva: empilhados no canto superior direito
        x = salvo.get("x", m["largura"] - largura - round(24 * e))
        y = salvo.get("y", round((24 + ordem * 134) * e))
        x = m["x"] + max(0, min(x, m["largura"] - largura))
        y = m["y"] + max(0, min(y, m["altura"] - altura))
        desktop.u.SetWindowPos(self.janelas[nome][1], NO_FUNDO, x, y, largura, altura, 0x0010 | 0x0040)

    def arrastar(self, nome):
        """Segue o mouse enquanto o botão estiver apertado e guarda onde o cartão ficou."""
        if self.config.dados["travar_widgets"] or nome not in self.janelas:
            return
        hwnd = self.janelas[nome][1]
        botao = 2 if _u.GetSystemMetrics(23) else 1  # botões do mouse invertidos
        inicio, r, p = w.POINT(), w.RECT(), w.POINT()
        _u.GetCursorPos(ctypes.byref(inicio))
        desktop.u.GetWindowRect(hwnd, ctypes.byref(r))
        limite = time.time() + 60
        while _u.GetAsyncKeyState(botao) & 0x8000 and time.time() < limite:
            _u.GetCursorPos(ctypes.byref(p))
            desktop.u.SetWindowPos(hwnd, None, r.left + p.x - inicio.x, r.top + p.y - inicio.y, 0, 0,
                                   0x0001 | 0x0004 | 0x0010)
            time.sleep(0.01)
        desktop.u.GetWindowRect(hwnd, ctypes.byref(r))
        meio = w.POINT((r.left + r.right) // 2, (r.top + r.bottom) // 2)
        for m in desktop.monitores():
            if m["x"] <= meio.x < m["x"] + m["largura"] and m["y"] <= meio.y < m["y"] + m["altura"]:
                self.config.dados["widgets"][nome].update(monitor=m["id"], x=r.left - m["x"], y=r.top - m["y"])
                self.config.salvar()
                break
        with self.trava:  # ajusta o tamanho ao monitor novo e traz de volta se ficou fora
            if nome in self.janelas:
                self._posicionar(nome, list(TIPOS).index(nome))

    def _vigiar(self):
        telas = desktop.monitores()
        while not self.saindo.wait(2):
            try:
                with self.trava:
                    agora = desktop.monitores()
                    mudou, telas = agora != telas, agora
                    self.aplicar()  # reabre o que sumiu quando o Explorer reinicia
                    for _, hwnd in self.janelas.values():  # um clique pode ter trazido o cartão para a frente
                        desktop.u.SetWindowPos(hwnd, NO_FUNDO, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
                    for ordem, nome in enumerate(TIPOS):
                        if mudou and nome in self.janelas:
                            self._posicionar(nome, ordem)
            except Exception as erro:  # um defeito aqui não derruba o resto do programa
                print(f"widgets: {erro}", flush=True)
