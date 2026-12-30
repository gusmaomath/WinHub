"""Chamadas do Windows: monitores, camada atrás dos ícones e tela cheia."""
import ctypes
from ctypes import wintypes as w

u = ctypes.WinDLL("user32", use_last_error=True)


def preparar_dpi():
    """Precisa rodar antes de qualquer janela: coordenadas em pixels reais por monitor."""
    u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))


def _assinar(nome, retorno, *args):
    f = getattr(u, nome)
    f.restype, f.argtypes = retorno, args


_assinar("FindWindowW", w.HWND, w.LPCWSTR, w.LPCWSTR)
_assinar("FindWindowExW", w.HWND, w.HWND, w.HWND, w.LPCWSTR, w.LPCWSTR)
_assinar("SetParent", w.HWND, w.HWND, w.HWND)
_assinar("GetParent", w.HWND, w.HWND)
_assinar("IsWindow", w.BOOL, w.HWND)
_assinar("ShowWindow", w.BOOL, w.HWND, ctypes.c_int)
_assinar("GetWindowRect", w.BOOL, w.HWND, ctypes.POINTER(w.RECT))
_assinar("GetWindowLongPtrW", ctypes.c_ssize_t, w.HWND, ctypes.c_int)
_assinar("SetWindowLongPtrW", ctypes.c_ssize_t, w.HWND, ctypes.c_int, ctypes.c_ssize_t)
_assinar("SetWindowPos", w.BOOL, w.HWND, w.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.UINT)
_assinar("SendMessageTimeoutW", ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, ctypes.c_void_p)
_assinar("GetForegroundWindow", w.HWND)
_assinar("GetClassNameW", ctypes.c_int, w.HWND, w.LPWSTR, ctypes.c_int)
_assinar("MonitorFromWindow", w.HMONITOR, w.HWND, w.DWORD)
_assinar("IsZoomed", w.BOOL, w.HWND)
_assinar("IsIconic", w.BOOL, w.HWND)
_assinar("IsWindowVisible", w.BOOL, w.HWND)
_Janela = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
_assinar("EnumWindows", w.BOOL, _Janela, w.LPARAM)
_dwm = ctypes.WinDLL("dwmapi")
_dwm.DwmGetWindowAttribute.argtypes = [w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD]


class _Info(ctypes.Structure):
    _fields_ = [("tamanho", w.DWORD), ("area", w.RECT), ("trabalho", w.RECT), ("marcas", w.DWORD),
                ("nome", w.WCHAR * 32)]


_assinar("GetMonitorInfoW", w.BOOL, w.HMONITOR, ctypes.POINTER(_Info))
_Visita = ctypes.WINFUNCTYPE(w.BOOL, w.HMONITOR, w.HDC, ctypes.POINTER(w.RECT), w.LPARAM)
_assinar("EnumDisplayMonitors", w.BOOL, w.HDC, ctypes.c_void_p, _Visita, w.LPARAM)


def _info(monitor):
    i = _Info()
    i.tamanho = ctypes.sizeof(i)
    u.GetMonitorInfoW(monitor, ctypes.byref(i))
    return i


def monitores():
    achados = []

    def visitar(monitor, *_):
        i = _info(monitor)
        r = i.area
        achados.append({"id": i.nome, "x": r.left, "y": r.top, "largura": r.right - r.left,
                        "altura": r.bottom - r.top, "principal": bool(i.marcas & 1)})
        return True

    u.EnumDisplayMonitors(None, None, _Visita(visitar), 0)
    return sorted(achados, key=lambda m: (not m["principal"], m["x"]))


def camada():
    """Janela que fica atrás dos ícones. No Windows 11 novo o WorkerW é filho do Progman."""
    progman = u.FindWindowW("Progman", None)
    u.SendMessageTimeoutW(progman, 0x052C, 0xD, 1, 0, 1000, None)
    filho = u.FindWindowExW(progman, None, "WorkerW", None)
    if filho:
        return filho
    # Windows mais antigo: WorkerW de topo, logo depois do que contém os ícones
    topo = u.FindWindowExW(None, None, "WorkerW", None)
    while topo:
        if u.FindWindowExW(topo, None, "SHELLDLL_DefView", None):
            return u.FindWindowExW(None, topo, "WorkerW", None)
        topo = u.FindWindowExW(None, topo, "WorkerW", None)
    return None


def prender(janela, fundo, m):
    """Coloca a janela dentro da camada, cobrindo o monitor m."""
    estilo = u.GetWindowLongPtrW(janela, -16)
    estilo &= ~(0x80000000 | 0x00C00000 | 0x00040000 | 0x00020000 | 0x00010000 | 0x00080000)
    u.SetWindowLongPtrW(janela, -16, estilo | 0x40000000)  # WS_CHILD
    ex = u.GetWindowLongPtrW(janela, -20)
    u.SetWindowLongPtrW(janela, -20, (ex & ~0x00040000) | 0x08000000 | 0x00000080)  # não ativa, sem botão
    u.SetParent(janela, fundo)
    base = w.RECT()
    u.GetWindowRect(fundo, ctypes.byref(base))
    # posição relativa à camada, que começa no canto da área virtual (pode ser negativo)
    u.SetWindowPos(janela, None, m["x"] - base.left, m["y"] - base.top, m["largura"], m["altura"],
                   0x0010 | 0x0020 | 0x0040)


def existe(janela):
    return bool(u.IsWindow(janela))


def _conta(janela):
    """Janela de programa de verdade: visível, não minimizada, não escondida pelo Windows."""
    if not u.IsWindowVisible(janela) or u.IsIconic(janela):
        return False
    if u.GetWindowLongPtrW(janela, -20) & (0x00000080 | 0x00000020):  # ferramenta ou atravessa cliques
        return False
    classe = ctypes.create_unicode_buffer(64)
    u.GetClassNameW(janela, classe, 64)
    if classe.value in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
        return False
    oculta = w.DWORD()
    _dwm.DwmGetWindowAttribute(janela, 14, ctypes.byref(oculta), ctypes.sizeof(oculta))  # DWMWA_CLOAKED
    return not oculta.value


def monitores_cobertos():
    """Ids dos monitores com uma janela maximizada ou em tela cheia, em foco ou não."""
    cobertos = set()

    def visitar(janela, _):
        if _conta(janela):
            i = _info(u.MonitorFromWindow(janela, 2))
            r = w.RECT()
            u.GetWindowRect(janela, ctypes.byref(r))
            a = i.area
            cheia = r.left <= a.left and r.top <= a.top and r.right >= a.right and r.bottom >= a.bottom
            if cheia or u.IsZoomed(janela):
                cobertos.add(i.nome)
        return True

    u.EnumWindows(_Janela(visitar), 0)
    return cobertos
