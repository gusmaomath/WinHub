"""Um WinHub só: abrir de novo apenas traz a janela do que já está rodando."""
import ctypes
import os
import threading
from ctypes import wintypes as w

_k = ctypes.WinDLL("kernel32", use_last_error=True)
_u = ctypes.WinDLL("user32")
_k.CreateEventW.argtypes, _k.CreateEventW.restype = [ctypes.c_void_p, w.BOOL, w.BOOL, w.LPCWSTR], w.HANDLE
_k.OpenEventW.argtypes, _k.OpenEventW.restype = [w.DWORD, w.BOOL, w.LPCWSTR], w.HANDLE
_k.SetEvent.argtypes = _k.CloseHandle.argtypes = [w.HANDLE]
_k.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
_u.SetForegroundWindow.argtypes = [w.HWND]
# a porta entra no nome para uma cópia de teste não chamar o programa instalado
_NOME = "WinHub.abrir." + os.environ.get("WINHUB_PORTA", "")


def chamar():
    """Pede ao WinHub aberto que apareça. False se não houver um que entenda o pedido."""
    evento = _k.OpenEventW(0x0002, False, _NOME)  # EVENT_MODIFY_STATE
    if not evento:
        return False
    _u.AllowSetForegroundWindow(-1)  # quem foi clicado agora cede a vez de ficar na frente
    _k.SetEvent(evento)
    _k.CloseHandle(evento)
    return True


def atender(abrir):
    evento = _k.CreateEventW(None, False, False, _NOME)

    def esperar():
        while _k.WaitForSingleObject(evento, 0xFFFFFFFF) == 0:
            try:
                abrir()
            except Exception as erro:  # um pedido que falhou não impede o próximo
                print(f"abrir: {erro}", flush=True)

    threading.Thread(target=esperar, daemon=True).start()


def para_frente(janela):
    _u.SetForegroundWindow(janela.native.Handle.ToInt64())
