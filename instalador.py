"""Instalador do WinHub (por usuário, sem pedir administrador).

Sem opções: pergunta e instala. --atualizar [--bandeja]: troca os arquivos sem perguntar.
WINHUB_TESTE=<pasta> instala nessa pasta sem atalhos, registro nem abrir o programa.
"""
import json
import os
import subprocess
import sys
import threading
import time
import tkinter as tk
import winreg
import zipfile
from pathlib import Path
from tkinter import messagebox, ttk

NOME = "WinHub"
TESTE = os.environ.get("WINHUB_TESTE", "")
DESTINO = Path(TESTE) if TESTE else Path(os.environ["LOCALAPPDATA"]) / "Programs" / NOME
RECURSOS = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
PACOTE = RECURSOS / "app.zip"
SEM_JANELA = 0x08000000


def versao():
    try:
        return json.loads((RECURSOS / "versao.json").read_text(encoding="utf-8"))["versao"]
    except (OSError, ValueError, KeyError):
        return "0.0.0"


def aberto():
    if TESTE:
        return False
    saida = subprocess.run(["tasklist", "/FI", "IMAGENAME eq WinHub.exe", "/NH"], capture_output=True,
                           creationflags=SEM_JANELA).stdout
    return b"WinHub.exe" in saida


def atalho(pasta_especial, exe):
    """Os caminhos vão por variáveis, sem montar texto de comando."""
    comando = ("$p=Join-Path ([Environment]::GetFolderPath($env:WH_PASTA)) 'WinHub.lnk';"
               "$a=(New-Object -ComObject WScript.Shell).CreateShortcut($p);"
               "$a.TargetPath=$env:WH_EXE;$a.WorkingDirectory=Split-Path $env:WH_EXE;$a.Save()")
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", comando], check=True,
                   env={**os.environ, "WH_PASTA": pasta_especial, "WH_EXE": str(exe)}, creationflags=SEM_JANELA)


def registrar(exe):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                          r"Software\Microsoft\Windows\CurrentVersion\Uninstall\WinHub") as k:
        for nome, valor in (("DisplayName", NOME), ("DisplayIcon", str(exe)), ("DisplayVersion", versao()),
                            ("InstallLocation", str(DESTINO)), ("UninstallString", f'"{exe}" --remover')):
            winreg.SetValueEx(k, nome, 0, winreg.REG_SZ, valor)


def instalar(progresso):
    """A pasta dados de uma instalação anterior não vem no pacote e é mantida."""
    DESTINO.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(PACOTE) as z:
        itens = z.infolist()
        for n, item in enumerate(itens, 1):
            z.extract(item, DESTINO)
            progresso(100 * n / len(itens))
    exe = DESTINO / "WinHub.exe"
    if not TESTE:
        registrar(exe)
    return exe


def abrir_programa(exe, bandeja):
    os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"  # o programa não usa a pasta temporária daqui
    subprocess.Popen([str(exe)] + (["--bandeja"] if bandeja else []), cwd=str(exe.parent))


def main():
    atualizando = "--atualizar" in sys.argv
    janela = tk.Tk()
    s = janela.winfo_fpixels("1i") / 96
    px = lambda v: round(v * s)
    janela.title(f"{'Atualização' if atualizando else 'Instalação'} do {NOME}")
    janela.resizable(False, False)
    janela.geometry(f"{px(420)}x{px(210)}+{(janela.winfo_screenwidth() - px(420)) // 2}"
                    f"+{(janela.winfo_screenheight() - px(210)) // 3}")
    texto = tk.Label(janela, font=("Segoe UI", 10), justify="left",
                     text=f"Atualizando para a versão {versao()}…" if atualizando
                     else f"Instalar o {NOME} {versao()} só para você, em:\n%LOCALAPPDATA%\\Programs\\{NOME}")
    texto.pack(padx=px(20), pady=(px(20), px(10)), anchor="w")
    area, iniciar = tk.BooleanVar(value=True), tk.BooleanVar(value=False)
    opcoes = tk.Frame(janela)
    if not atualizando:
        opcoes.pack(anchor="w", padx=px(20))
        ttk.Checkbutton(opcoes, text="Criar atalho na área de trabalho", variable=area).pack(anchor="w")
        ttk.Checkbutton(opcoes, text="Iniciar com o Windows", variable=iniciar).pack(anchor="w")
    barra = ttk.Progressbar(janela, maximum=100, length=px(380))
    botao = ttk.Button(janela, text="Instalar")
    estado = {"valor": 0, "fim": False, "erro": None}

    def trabalhar(criar_area, com_windows):
        try:
            limite = time.time() + 40
            while aberto():
                if time.time() > limite:
                    raise OSError("feche o WinHub (ícone perto do relógio, Sair) e tente de novo")
                time.sleep(0.5)
            exe = instalar(lambda v: estado.update(valor=v))
            if not atualizando and not TESTE:
                atalho("Programs", exe)
                if criar_area:
                    atalho("Desktop", exe)
                if com_windows:
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run",
                                        0, winreg.KEY_SET_VALUE) as k:
                        winreg.SetValueEx(k, NOME, 0, winreg.REG_SZ, f'"{exe}" --bandeja')
        except (OSError, zipfile.BadZipFile, subprocess.CalledProcessError) as erro:
            estado["erro"] = erro
        estado["fim"] = True

    def comecar():
        botao.pack_forget()
        opcoes.pack_forget()
        barra.pack(pady=px(10))
        threading.Thread(target=trabalhar, args=(area.get(), iniciar.get()), daemon=True).start()
        acompanhar()

    def acompanhar():
        barra["value"] = estado["valor"]
        if not estado["fim"]:
            return janela.after(100, acompanhar)
        if estado["erro"] and not TESTE:
            messagebox.showerror(NOME, f"Não consegui instalar:\n{estado['erro']}")
        exe = DESTINO / "WinHub.exe"
        if not TESTE and exe.is_file() and not aberto():
            abrir_programa(exe, "--bandeja" in sys.argv)
        janela.destroy()

    if atualizando:
        janela.protocol("WM_DELETE_WINDOW", lambda: None)
        janela.after(50, comecar)
    else:
        botao.configure(command=comecar)
        botao.pack(side="bottom", pady=px(14))
    janela.mainloop()
    sys.exit(1 if estado["erro"] else 0)


if __name__ == "__main__":
    main()
