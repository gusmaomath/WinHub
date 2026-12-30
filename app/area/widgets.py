"""Controle de mídia clicável: um cartão preso à área de trabalho, abaixo de todas as janelas.

Os outros widgets são desenhados na própria cena (papel.py). Este é uma janela porque tem botões,
e o que fica atrás dos ícones não recebe cliques.
"""
import ctypes
import sys
import threading
import time
from ctypes import wintypes as w
from pathlib import Path

import webview

from area import desktop
from nucleo import midia
from informacoes import musica
from nucleo.caminhos import INTERFACE

PAGINA = INTERFACE / "widget.html"
LARGURA, ALTURA = 340, 120

_u = ctypes.WinDLL("user32")
_u.GetCursorPos.argtypes = [ctypes.POINTER(w.POINT)]
_u.GetAsyncKeyState.restype = ctypes.c_short
_u.SetForegroundWindow.argtypes = [w.HWND]
_u.MonitorFromPoint.restype, _u.MonitorFromPoint.argtypes = w.HMONITOR, [w.POINT, w.DWORD]
_dwm = ctypes.WinDLL("dwmapi")
_dwm.DwmSetWindowAttribute.argtypes = [w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD]
_shcore = ctypes.WinDLL("shcore")
_shcore.GetDpiForMonitor.argtypes = [w.HMONITOR, ctypes.c_int, ctypes.POINTER(w.UINT), ctypes.POINTER(w.UINT)]

NO_FUNDO = w.HWND(1)  # HWND_BOTTOM


def escala(monitor):
    ponto = w.POINT(monitor["x"] + 1, monitor["y"] + 1)
    dpi, outro = w.UINT(96), w.UINT()
    _shcore.GetDpiForMonitor(_u.MonitorFromPoint(ponto, 2), 0, ctypes.byref(dpi), ctypes.byref(outro))
    return dpi.value / 96


class Api:
    """O que o cartão pode pedir."""

    def __init__(self, modulo):
        self._modulo = modulo

    def idioma_url(self):
        return f"{midia.BASE}/cena/idioma.js"

    def midia(self):
        return musica.estado()

    def comandar(self, acao):
        musica.comandar(str(acao))

    def arrastar(self):
        self._modulo.arrastar()


class Widgets:
    def __init__(self, config):
        self.config = config
        self.janela = self.hwnd = None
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
            self._fechar()

    def aplicar(self):
        if not self.pronto or self.saindo.is_set():
            return
        with self.trava:
            if not self.config.dados["midia"]["ligado"]:
                return self._fechar()
            if not (self.hwnd and desktop.existe(self.hwnd)):
                self._fechar()
                self._abrir()
            self._posicionar()

    def _abrir(self):
        em_foco = desktop.u.GetForegroundWindow()
        janela = webview.create_window("WinHub Mídia", str(PAGINA), js_api=Api(self), x=-32000, y=-32000,
                                       width=LARGURA, height=ALTURA, min_size=(100, 60), frameless=True,
                                       easy_drag=False, focus=False, background_color="#070a1c")
        if not janela.events.shown.wait(15):
            raise OSError("o controle de mídia não abriu")
        hwnd = janela.native.Handle.ToInt64()
        ex = desktop.u.GetWindowLongPtrW(hwnd, -20)
        # sem botão na barra de tarefas e sem pegar o foco ao clicar
        desktop.u.SetWindowLongPtrW(hwnd, -20, (ex & ~0x00040000) | 0x08000000 | 0x00000080)
        # o Progman como dono mantém o cartão visível com Win+D
        desktop.u.SetWindowLongPtrW(hwnd, -8, desktop.u.FindWindowW("Progman", None))
        redondo = ctypes.c_int(2)
        _dwm.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(redondo), ctypes.sizeof(redondo))
        self.janela, self.hwnd = janela, hwnd
        if em_foco:  # a janela nova toma o foco ao ser criada; devolve a quem estava
            _u.SetForegroundWindow(em_foco)

    def _fechar(self):
        janela, self.janela, self.hwnd = self.janela, None, None
        if janela:
            try:
                janela.destroy()
            except Exception as erro:  # pode ter sumido junto com o Explorer
                print(f"mídia: {erro}", flush=True)

    def _posicionar(self):
        telas = desktop.monitores()
        salvo = self.config.dados["midia"]
        m = next((t for t in telas if t["id"] == salvo["monitor"]), telas[0])
        e = escala(m)
        largura, altura = round(LARGURA * e), round(ALTURA * e)
        # sem posição salva: canto inferior direito
        x = salvo["x"] if salvo["x"] is not None else m["largura"] - largura - round(24 * e)
        y = salvo["y"] if salvo["y"] is not None else m["altura"] - altura - round(80 * e)
        x = m["x"] + max(0, min(x, m["largura"] - largura))
        y = m["y"] + max(0, min(y, m["altura"] - altura))
        desktop.u.SetWindowPos(self.hwnd, NO_FUNDO, x, y, largura, altura, 0x0010 | 0x0040)

    def arrastar(self):
        """Segue o mouse enquanto o botão estiver apertado e guarda onde o cartão ficou."""
        hwnd = self.hwnd
        if self.config.dados["travar_widgets"] or not hwnd:
            return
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
                self.config.dados["midia"].update(monitor=m["id"], x=r.left - m["x"], y=r.top - m["y"])
                self.config.salvar()
                break
        with self.trava:
            if self.hwnd:
                self._posicionar()

    def _vigiar(self):
        while not self.saindo.wait(2):
            try:
                self.aplicar()  # reabre o que sumiu e devolve o cartão para trás das janelas
            except Exception as erro:  # um defeito aqui não derruba o resto do programa
                print(f"mídia: {erro}", flush=True)
