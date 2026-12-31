"""Módulo lançador: janela de busca chamada pelo atalho global."""
import base64
import ctypes
import io
import json
import sys
import threading
from ctypes import wintypes as w

import webview
from PIL import ImageGrab

from pesquisa import atalho
from pesquisa import busca
from nucleo import config
from area import desktop
from pesquisa import icones
from nucleo import midia

PAGINA = f"{midia.BASE}/busca/lancador.html"
_u = ctypes.WinDLL("user32")
_u.GetCursorPos.argtypes = [ctypes.POINTER(w.POINT)]
_u.MonitorFromPoint.restype, _u.MonitorFromPoint.argtypes = w.HMONITOR, [w.POINT, w.DWORD]
_u.SetForegroundWindow.argtypes = [w.HWND]
_u.SetWindowRgn.argtypes = [w.HWND, ctypes.c_void_p, w.BOOL]
_gdi = ctypes.WinDLL("gdi32")
_gdi.CreateRoundRectRgn.argtypes, _gdi.CreateRoundRectRgn.restype = [ctypes.c_int] * 6, ctypes.c_void_p
_shcore = ctypes.WinDLL("shcore")
_dwm = ctypes.WinDLL("dwmapi")
_dwm.DwmSetWindowAttribute.argtypes = [w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD]


def altura_para(estilo):
    return 72 + estilo["resultados"] * 48 + 14
_shcore.GetDpiForMonitor.argtypes = [w.HMONITOR, ctypes.c_int, ctypes.POINTER(w.UINT), ctypes.POINTER(w.UINT)]


def cobre_a_tela(classe, janela, monitor, maximizada_comum):
    """Janela e monitor são (esquerda, topo, direita, baixo). Área de trabalho e barra não contam."""
    if classe in ("Progman", "WorkerW", "Shell_TrayWnd") or maximizada_comum:
        return False
    return janela[0] <= monitor[0] and janela[1] <= monitor[1] and janela[2] >= monitor[2] and janela[3] >= monitor[3]


class _Monitor(ctypes.Structure):
    _fields_ = [("tamanho", w.DWORD), ("tela", w.RECT), ("util", w.RECT), ("marcas", w.DWORD)]


def em_tela_cheia():
    """Jogo, vídeo ou apresentação tomando a tela. O estado "ocupado" do Windows sozinho não serve: ele
    continua ligado com o jogo aberto atrás e a área de trabalho na frente."""
    estado = ctypes.c_int()
    if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(estado)) == 0 and estado.value in (3, 4):
        return True
    u = ctypes.WinDLL("user32")  # próprio daqui, para as assinaturas não mexerem com as do resto do módulo
    u.GetForegroundWindow.restype = w.HWND
    u.MonitorFromWindow.restype = ctypes.c_void_p
    u.MonitorFromWindow.argtypes = [w.HWND, w.DWORD]
    u.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    u.GetWindowLongW.argtypes = [w.HWND, ctypes.c_int]
    u.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
    u.GetWindowRect.argtypes = [w.HWND, ctypes.c_void_p]
    u.IsZoomed.argtypes = [w.HWND]
    janela = u.GetForegroundWindow()
    if not janela:
        return False
    classe = ctypes.create_unicode_buffer(64)
    u.GetClassNameW(janela, classe, 64)
    r, info = w.RECT(), _Monitor(tamanho=ctypes.sizeof(_Monitor))
    u.GetWindowRect(janela, ctypes.byref(r))
    if not u.GetMonitorInfoW(u.MonitorFromWindow(janela, 2), ctypes.byref(info)):
        return False
    # maximizada com barra de título é uma janela comum (com a barra oculta ela também cobre o monitor)
    comum = bool(u.IsZoomed(janela)) and u.GetWindowLongW(janela, -16) & 0x00C00000 == 0x00C00000
    m = info.tela
    return cobre_a_tela(classe.value, (r.left, r.top, r.right, r.bottom), (m.left, m.top, m.right, m.bottom), comum)

class Api:
    """O que a janela de busca pode pedir."""

    def __init__(self, modulo):
        self._modulo = modulo
        self._icones = {}

    def procurar(self, texto):
        return self._modulo.busca.procurar(str(texto))[:self._modulo.estilo()["resultados"]]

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
        self.janela = webview.create_window("WinHub lançador", PAGINA, js_api=Api(self), width=640,
                                            height=440, frameless=True, easy_drag=False, on_top=True,
                                            hidden=True, background_color="#070a1c")
        self.janela.events.closing += self._ao_fechar

    def iniciar(self):
        if not self.janela.events.loaded.wait(20):
            raise OSError("a janela do lançador não abriu")
        self.hwnd = self.janela.native.Handle.ToInt64()
        ex = desktop.u.GetWindowLongPtrW(self.hwnd, -20)
        desktop.u.SetWindowLongPtrW(self.hwnd, -20, (ex & ~0x00040000) | 0x00000080)  # fora da barra de tarefas
        sem_canto = ctypes.c_int(1)  # o recorte dos cantos é o nosso, com o raio escolhido
        _dwm.DwmSetWindowAttribute(self.hwnd, 33, ctypes.byref(sem_canto), 4)
        sem_borda = w.DWORD(0xFFFFFFFE)  # o Windows 11 desenharia um contorno próprio
        _dwm.DwmSetWindowAttribute(self.hwnd, 34, ctypes.byref(sem_borda), 4)
        self._na_janela(self._ligar_perda_de_foco)
        self.busca.atualizar()
        self.atalho.ligar(self.config.dados["atalho"])

    def estilo(self):
        return {**config.BUSCA, **self.config.dados["busca"]}

    def _fundo(self, x, y, largura, altura):
        """A tela atrás da janela, só na memória, para o vidro desfocar e distorcer."""
        try:
            img = ImageGrab.grab((x, y, x + largura, y + altura), all_screens=True).convert("RGB")
            saida = io.BytesIO()
            img.save(saida, "JPEG", quality=88)
            return "data:image/jpeg;base64," + base64.b64encode(saida.getvalue()).decode()
        except OSError as erro:
            print(f"lançador: {erro}", flush=True)
            return ""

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
            elif not (self.config.dados.get("ignorar_tela_cheia") and em_tela_cheia()):
                self.mostrar()

    def mostrar(self):
        self.anterior = desktop.u.GetForegroundWindow()
        estilo = self.estilo()
        ponto = w.POINT()
        escolhido = next((m for m in desktop.monitores() if m["id"] == estilo["monitor"]), None)
        if escolhido:  # um monitor fixo; desligado ou não escolhido, vale onde está o mouse
            ponto = w.POINT(escolhido["x"] + escolhido["largura"] // 2, escolhido["y"] + escolhido["altura"] // 2)
        else:
            _u.GetCursorPos(ctypes.byref(ponto))
        monitor = _u.MonitorFromPoint(ponto, 2)
        dpi, outro = w.UINT(96), w.UINT()
        _shcore.GetDpiForMonitor(monitor, 0, ctypes.byref(dpi), ctypes.byref(outro))
        area = desktop._info(monitor).trabalho
        largura = min(round(estilo["largura"] * dpi.value / 96), area.right - area.left)
        altura = min(round(altura_para(estilo) * dpi.value / 96), area.bottom - area.top)
        x = area.left + round((area.right - area.left - largura) * estilo["pos_x"] / 100)
        y = area.top + round((area.bottom - area.top - altura) * estilo["pos_y"] / 100)
        self.busca.atualizar()
        if self.visivel():  # reabrir não pode fotografar a própria janela
            self._na_janela(self.janela.native.Hide)
        fundo = self._fundo(x, y, largura, altura)
        self.janela.evaluate_js(f"preparar({json.dumps(estilo)}, {json.dumps(fundo)}, {json.dumps(midia.BASE)})")

        raio = 0 if estilo["tema"] == "linha" else round(estilo["raio"] * dpi.value / 96)

        def abrir():
            desktop.u.SetWindowPos(self.hwnd, w.HWND(-1), x, y, largura, altura, 0x0010)
            self.janela.native.Show()
            desktop.u.SetWindowPos(self.hwnd, w.HWND(-1), x, y, largura, altura, 0x0010)
            # a janela passa a ter a forma do painel: sem sobra em volta (o Windows fica dono da região)
            _u.SetWindowRgn(self.hwnd, _gdi.CreateRoundRectRgn(0, 0, largura + 1, altura + 1, raio * 2, raio * 2) if raio else None, True)
            _u.SetForegroundWindow(self.hwnd)
            self.janela.native.Activate()
            self.janela.native.browser.webview.Focus()

        self._na_janela(abrir)
        self.janela.evaluate_js("abrir()")


    def esconder(self, devolver_foco=True):
        anterior = self.anterior
        self._na_janela(self.janela.native.Hide)
        self.janela.evaluate_js("window.limpar && limpar()")  # não guarda a foto da tela
        if devolver_foco and anterior:
            _u.SetForegroundWindow(anterior)
