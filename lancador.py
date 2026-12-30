"""Módulo lançador: janela de busca chamada pelo atalho global."""
import ctypes
import sys
import threading
from ctypes import wintypes as w
from pathlib import Path

import webview

import atalho
import busca
import desktop
import icones

PAGINA = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "lancador.html"
LARGURA, ALTURA = 640, 440

_u = ctypes.WinDLL("user32")
_u.GetCursorPos.argtypes = [ctypes.POINTER(w.POINT)]
_u.MonitorFromPoint.restype, _u.MonitorFromPoint.argtypes = w.HMONITOR, [w.POINT, w.DWORD]
_u.SetForegroundWindow.argtypes = [w.HWND]
_shcore = ctypes.WinDLL("shcore")
_shcore.GetDpiForMonitor.argtypes = [w.HMONITOR, ctypes.c_int, ctypes.POINTER(w.UINT), ctypes.POINTER(w.UINT)]


class Api:
    """O que a janela de busca pode pedir."""

    def __init__(self, modulo):
        self._modulo = modulo
        self._icones = {}

    def procurar(self, texto):
        return self._modulo.busca.procurar(str(texto))

    def icone(self, chave):
        alvo = self._modulo.busca.caminho_do_icone(str(chave))
        if alvo and alvo not in self._icones:
            self._icones[alvo] = icones.icone(alvo)
        return self._icones.get(alvo, "")

    def abrir(self, chave):
        self._modulo.esconder(devolver_foco=False)
        self._modulo.busca.abrir(str(chave))

    def fechar(self):
        self._modulo.esconder()


class Lancador:
    def __init__(self, config):
        self.config = config
        self.busca = busca.Busca()
        self.atalho = atalho.Atalho(self.alternar)
        self.saindo = False
        self.anterior = None
        self.hwnd = None
        self.trava = threading.Lock()
        # criada escondida antes de webview.start, para abrir sem demora
        self.janela = webview.create_window("WinHub lançador", str(PAGINA), js_api=Api(self), width=LARGURA,
                                            height=ALTURA, frameless=True, easy_drag=False, on_top=True,
                                            hidden=True, background_color="#14171e")
        self.janela.events.closing += self._ao_fechar

    def iniciar(self):
        if not self.janela.events.loaded.wait(20):
            raise OSError("a janela do lançador não abriu")
        self.hwnd = self.janela.native.Handle.ToInt64()
        ex = desktop.u.GetWindowLongPtrW(self.hwnd, -20)
        desktop.u.SetWindowLongPtrW(self.hwnd, -20, (ex & ~0x00040000) | 0x00000080)  # fora da barra de tarefas
        self._na_janela(self._ligar_perda_de_foco)
        self.busca.atualizar()
        self.atalho.ligar(self.config.dados["atalho"])

    def trocar_atalho(self, nome):
        return self.atalho.ligar(nome)

    def parar(self):
        self.saindo = True
        self.atalho.desligar()
        self.janela.destroy()

    def _ao_fechar(self):
        if self.saindo:
            return True
        self.esconder()
        return False

    def _na_janela(self, funcao):
        from System import Action  # disponível depois que o pywebview carregou o .NET
        self.janela.native.Invoke(Action(funcao))

    def _ligar_perda_de_foco(self):
        self.janela.native.Deactivate += lambda *_: self.janela.native.Hide()

    def visivel(self):
        return bool(self.hwnd and desktop.u.IsWindowVisible(self.hwnd))

    def alternar(self):
        with self.trava:
            if self.visivel():
                self.esconder()
            else:
                self.mostrar()

    def mostrar(self):
        self.anterior = desktop.u.GetForegroundWindow()
        ponto = w.POINT()
        _u.GetCursorPos(ctypes.byref(ponto))
        monitor = _u.MonitorFromPoint(ponto, 2)
        dpi, outro = w.UINT(96), w.UINT()
        _shcore.GetDpiForMonitor(monitor, 0, ctypes.byref(dpi), ctypes.byref(outro))
        area = desktop._info(monitor).trabalho
        largura = min(round(LARGURA * dpi.value / 96), area.right - area.left)
        altura = round(ALTURA * dpi.value / 96)
        x = (area.left + area.right - largura) // 2
        y = area.top + (area.bottom - area.top - altura) // 4
        self.busca.atualizar()

        def abrir():
            desktop.u.SetWindowPos(self.hwnd, w.HWND(-1), x, y, largura, altura, 0x0010)
            self.janela.native.Show()
            desktop.u.SetWindowPos(self.hwnd, w.HWND(-1), x, y, largura, altura, 0x0010)
            _u.SetForegroundWindow(self.hwnd)
            self.janela.native.Activate()
            self.janela.native.browser.webview.Focus()

        self._na_janela(abrir)
        self.janela.evaluate_js("abrir()")

    def esconder(self, devolver_foco=True):
        anterior = self.anterior
        self._na_janela(self.janela.native.Hide)
        if devolver_foco and anterior:
            _u.SetForegroundWindow(anterior)
