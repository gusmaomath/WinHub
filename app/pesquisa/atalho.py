"""Atalho de teclado que funciona em qualquer programa."""
import ctypes
import threading
from ctypes import wintypes as w

_u = ctypes.WinDLL("user32", use_last_error=True)
_k = ctypes.WinDLL("kernel32")
_u.RegisterHotKey.argtypes = [w.HWND, ctypes.c_int, w.UINT, w.UINT]
_u.UnregisterHotKey.argtypes = [w.HWND, ctypes.c_int]
_u.GetMessageW.argtypes = [ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT]
_u.PostThreadMessageW.argtypes = [w.DWORD, w.UINT, w.WPARAM, w.LPARAM]

# nome -> (teclas modificadoras, tecla, como aparece na tela)
OPCOES = {
    "ctrl+shift+space": (0x0002 | 0x0004, 0x20, "Ctrl + Shift + Espaço"),
    "alt+space": (0x0001, 0x20, "Alt + Espaço"),
    "alt+shift+space": (0x0001 | 0x0004, 0x20, "Alt + Shift + Espaço"),
    "ctrl+space": (0x0002, 0x20, "Ctrl + Espaço"),
}


class Atalho:
    def __init__(self, acao):
        self.acao = acao
        self.linha = None
        self.erro = ""

    def ligar(self, nome):
        """Registra o atalho. Se outro programa já o usa, devolve False e explica em .erro."""
        self.desligar()
        mods, tecla, rotulo = OPCOES.get(nome, OPCOES["ctrl+shift+space"])
        pronto, deu = threading.Event(), []

        def ouvir():  # o registro vale só para a linha que o fez
            _u.PeekMessageW(ctypes.byref(w.MSG()), None, 0, 0, 0)  # cria a fila antes de avisar
            ok = _u.RegisterHotKey(None, 1, mods | 0x4000, tecla)
            deu.append(bool(ok))
            pronto.set()
            if not ok:
                return
            msg = w.MSG()
            while _u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == 0x0312:  # WM_HOTKEY
                    threading.Thread(target=self.acao, daemon=True).start()
            _u.UnregisterHotKey(None, 1)

        self.linha = threading.Thread(target=ouvir, daemon=True)
        self.linha.start()
        pronto.wait(3)
        ok = bool(deu) and deu[0]
        self.erro = "" if ok else f"{rotulo} já está em uso por outro programa. Escolha outro atalho."
        if not ok:
            self.linha = None
        return ok

    def desligar(self):
        if self.linha and self.linha.is_alive():
            _u.PostThreadMessageW(self.linha.native_id, 0x0012, 0, 0)  # WM_QUIT
            self.linha.join(2)
        self.linha = None
