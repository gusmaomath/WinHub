"""Modo claro ou escuro do programa: o escolhido, ou o que o Windows usa."""
import ctypes
import winreg

FUNDO = {True: "#0a0e22", False: "#ffffff"}  # a mesma superfície de interface/tokens.css


def windows_escuro():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return not winreg.QueryValueEx(k, "AppsUseLightTheme")[0]
    except OSError:
        return True


def escuro(escolha):
    return windows_escuro() if escolha == "sistema" else escolha != "claro"


def barra_de_titulo(janela, escolha):
    """A barra de título acompanha o programa, e não só o Windows."""
    if not janela or not getattr(janela, "native", None):
        return
    valor = ctypes.c_int(escuro(escolha))
    ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(janela.native.Handle.ToInt64()), 20,
                                               ctypes.byref(valor), 4)
