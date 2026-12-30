"""Iniciar com o Windows e desinstalar."""
import ctypes
import os
import subprocess
import sys
import winreg
from pathlib import Path

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
DESINSTALAR = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\WinHub"
INSTALADO = bool(getattr(sys, "frozen", False))


def inicia_com_windows():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as k:
            winreg.QueryValueEx(k, "WinHub")
        return True
    except OSError:
        return False


def definir_inicio(ligado):
    if not INSTALADO:
        raise ValueError("Iniciar com o Windows só funciona no programa instalado.")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as k:
        if ligado:
            winreg.SetValueEx(k, "WinHub", 0, winreg.REG_SZ, f'"{sys.executable}" --bandeja')
        else:
            try:
                winreg.DeleteValue(k, "WinHub")
            except FileNotFoundError:
                pass


def remover():
    """Desinstala. A pasta dados (seus ajustes) fica."""
    if not INSTALADO:
        return
    if ctypes.windll.user32.MessageBoxW(None, "Remover o WinHub deste computador?\nSeus ajustes serão mantidos.\n"
                                        "Feche o WinHub antes (ícone perto do relógio, Sair).", "WinHub", 0x24) != 6:
        return
    definir_inicio(False)
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, DESINSTALAR)
    except OSError:
        pass
    # espera este processo sair; depois apaga só o que o instalador colocou
    comando = ("Start-Sleep 3; foreach($p in 'Programs','Desktop'){Remove-Item -LiteralPath (Join-Path "
               "([Environment]::GetFolderPath($p)) 'WinHub.lnk') -ErrorAction SilentlyContinue};"
               "foreach($i in 'WinHub.exe','_internal'){Remove-Item -LiteralPath (Join-Path $env:WH_DIR $i) "
               "-Recurse -Force -ErrorAction SilentlyContinue}")
    subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", comando], cwd=os.environ["TEMP"],
                     env={**os.environ, "WH_DIR": str(Path(sys.executable).parent)}, creationflags=0x08000000)
