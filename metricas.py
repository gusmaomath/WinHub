"""Uso de processador e memória, direto do Windows."""
import ctypes
import threading
from ctypes import wintypes as w

_k = ctypes.WinDLL("kernel32")


class _Memoria(ctypes.Structure):
    _fields_ = [("tamanho", w.DWORD), ("carga", w.DWORD)] + [(n, ctypes.c_ulonglong) for n in (
        "total", "livre", "pagina", "pagina_livre", "virtual", "virtual_livre", "extra")]


def _tempos():
    ocioso, nucleo, usuario = w.FILETIME(), w.FILETIME(), w.FILETIME()
    _k.GetSystemTimes(ctypes.byref(ocioso), ctypes.byref(nucleo), ctypes.byref(usuario))
    valor = lambda t: (t.dwHighDateTime << 32) | t.dwLowDateTime
    return valor(ocioso), valor(nucleo) + valor(usuario)  # o tempo de núcleo já inclui o ocioso


class Medidor:
    def __init__(self):
        self.anterior = _tempos()
        self.cpu = 0.0
        self.trava = threading.Lock()

    def ler(self):
        with self.trava:
            ocioso, total = _tempos()
            d_total = total - self.anterior[1]
            if d_total > 2_000_000:  # pelo menos ~0,2 s de tempo somado, senão repete o último
                self.cpu = max(0.0, min(100.0, 100 * (1 - (ocioso - self.anterior[0]) / d_total)))
                self.anterior = ocioso, total
        m = _Memoria()
        m.tamanho = ctypes.sizeof(m)
        _k.GlobalMemoryStatusEx(ctypes.byref(m))
        gb = 1024 ** 3
        return {"cpu": round(self.cpu), "memoria": m.carga,
                "usada": round((m.total - m.livre) / gb, 1), "total": round(m.total / gb, 1)}
