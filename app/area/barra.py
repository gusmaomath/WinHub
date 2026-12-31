"""Barra de tarefas transparente, por um componente nosso dentro do Explorer."""
import ctypes
import threading
import time
from ctypes import wintypes as w

from area import barra_nativa
from nucleo.config import DADOS

_u = ctypes.WinDLL("user32")
_u.FindWindowExW.restype, _u.FindWindowExW.argtypes = w.HWND, [w.HWND, w.HWND, w.LPCWSTR, w.LPCWSTR]
_u.FindWindowW.restype, _u.FindWindowW.argtypes = w.HWND, [w.LPCWSTR, w.LPCWSTR]
_u.SetWindowRgn.argtypes = [w.HWND, w.HRGN, w.BOOL]
_u.GetWindowLongPtrW.restype, _u.GetWindowLongPtrW.argtypes = ctypes.c_ssize_t, [w.HWND, ctypes.c_int]
_u.SetWindowLongPtrW.argtypes = [w.HWND, ctypes.c_int, ctypes.c_ssize_t]
_u.SetLayeredWindowAttributes.argtypes = [w.HWND, w.DWORD, w.BYTE, w.DWORD]


class _Accent(ctypes.Structure):
    _fields_ = [("estado", ctypes.c_int), ("bandeiras", ctypes.c_int), ("cor", ctypes.c_uint), ("animacao", ctypes.c_int)]


class _Composicao(ctypes.Structure):
    _fields_ = [("atributo", ctypes.c_int), ("dados", ctypes.c_void_p), ("tamanho", ctypes.c_size_t)]


_u.SetWindowCompositionAttribute.argtypes = [w.HWND, ctypes.POINTER(_Composicao)]


def barras():
    principal = _u.FindWindowW("Shell_TrayWnd", None)
    achadas, h = [principal] if principal else [], None
    while h := _u.FindWindowExW(None, h, "Shell_SecondaryTrayWnd", None):
        achadas.append(h)
    return achadas


def _devolver(hwnd):
    """Desfaz o que versões anteriores faziam na barra: recorte, opacidade e cor."""
    _u.SetWindowRgn(hwnd, None, True)
    estilo = _u.GetWindowLongPtrW(hwnd, -20)
    if estilo & 0x80000:
        _u.SetLayeredWindowAttributes(hwnd, 0, 255, 2)
        _u.SetWindowLongPtrW(hwnd, -20, estilo & ~0x80000)
    nada = _Accent(0, 0, 0, 0)
    dados = _Composicao(19, ctypes.cast(ctypes.byref(nada), ctypes.c_void_p), ctypes.sizeof(nada))
    _u.SetWindowCompositionAttribute(hwnd, ctypes.byref(dados))


class Barra:
    def __init__(self, config):
        self.config = config
        self.saindo = threading.Event()
        self.trava = threading.Lock()
        self.nativa = barra_nativa.Transparencia(DADOS / "barra", lambda: self._injetando(True))
        self.aviso = ""

    def _injetando(self, sim):
        if bool(self.config.dados.get("barra_injetando")) != sim:
            self.config.dados["barra_injetando"] = sim
            self.config.salvar()

    def _transparencia(self, ligar):
        """Devolve True se o fundo está por conta da nossa DLL."""
        try:
            self.nativa.ajustar(ligar)
        except barra_nativa.ExplorerCaiu as erro:
            print(f"barra: {erro}", flush=True)
            self.aviso = str(erro)
            self.config.dados["barra"]["transparente"] = False
            self.config.salvar()
            ligar = False
        else:
            if ligar:
                self.aviso = self.nativa.erro
        if not ligar or time.time() - self.nativa.quando >= 30:
            self._injetando(False)  # passou do período arriscado
        return ligar

    def iniciar(self):
        if self.config.dados.get("barra_injetando"):  # fechou no meio do carregamento: não tenta de novo sozinho
            self.config.dados["barra"]["transparente"] = False
            self.aviso = "A barra transparente foi desligada porque algo fechou logo depois de ligá-la."
            self._injetando(False)
        if self.config.dados.get("barra_mudada"):  # o programa fechou de repente: devolve a barra
            for hwnd in barras():
                _devolver(hwnd)
            self.config.dados["barra_mudada"] = False
            self.config.salvar()
        threading.Thread(target=self._vigiar, daemon=True).start()

    def aplicar(self):
        """A barra só fica transparente ou como o Windows a desenha."""
        with self.trava:
            ajustes = self.config.dados["barra"]
            self._transparencia(bool(ajustes["ligado"] and ajustes.get("transparente") and not self.saindo.is_set()))

    def parar(self):
        self.saindo.set()
        with self.trava:
            self.nativa.soltar()
            self._injetando(False)

    def _vigiar(self):
        # repete enquanto ligada: o Explorer pode reiniciar, e o período arriscado precisa terminar
        while not self.saindo.wait(0.6):
            try:
                if self.config.dados["barra"]["ligado"]:
                    self.aplicar()
            except Exception as erro:  # um defeito aqui não derruba o resto do programa
                print(f"barra: {erro}", flush=True)
