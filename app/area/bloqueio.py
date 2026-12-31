"""Usa o fundo de um monitor como imagem da tela de bloqueio (e de senha) do Windows.

Lá o Windows só aceita imagem parada: é uma foto do que o WinHub está desenhando, sem os widgets.
"""
import os
import subprocess
import time

from nucleo import config

# a tela de bloqueio só se troca pela API do Windows (WinRT), que o PowerShell alcança sem nada a instalar
DEFINIR = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
[void][Windows.System.UserProfile.LockScreen,Windows.System.UserProfile,ContentType=WindowsRuntime]
$metodos = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 }
$comValor = ($metodos | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
$semValor = ($metodos | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' })[0]
$arquivo = $comValor.MakeGenericMethod([Windows.Storage.StorageFile]).Invoke($null, @([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:WINHUB_IMAGEM)))
$arquivo.Wait()
$semValor.Invoke($null, @([Windows.System.UserProfile.LockScreen]::SetImageFileAsync($arquivo.Result))).Wait()
"""


def fotografar(janela):
    """PNG do que a página da janela está desenhando, mesmo com outras janelas por cima."""
    from System import Action  # disponíveis depois que o pywebview carregou o .NET
    from System.IO import MemoryStream
    from Microsoft.Web.WebView2.Core import CoreWebView2CapturePreviewImageFormat as Formato

    saida, tarefa = MemoryStream(), []
    janela.native.Invoke(Action(lambda: tarefa.append(
        janela.native.webview.CoreWebView2.CapturePreviewAsync(Formato.Png, saida))))
    if not tarefa or not tarefa[0].Wait(15000):
        raise OSError("Não consegui fotografar o fundo.")
    return bytes(saida.ToArray())


def definir(caminho):
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", DEFINIR],
                       env={**os.environ, "WINHUB_IMAGEM": str(caminho)}, capture_output=True, timeout=40,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    if r.returncode:
        print(f"bloqueio: {r.stderr.decode('mbcs', 'replace')[:600]}", flush=True)
        raise OSError("O Windows não aceitou a imagem na tela de bloqueio.")


def usar(janela):
    """Fotografa a janela do papel de parede (sem os widgets) e manda para a tela de bloqueio."""
    janela.evaluate_js("document.documentElement.classList.add('foto')")
    try:
        time.sleep(0.5)  # tempo de a página redesenhar
        imagem = fotografar(janela)
    finally:
        janela.evaluate_js("document.documentElement.classList.remove('foto')")
    pasta = config.DADOS / "bloqueio"
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / f"tela-{int(time.time())}.png"  # nome novo: o Windows guarda a anterior pelo nome
    caminho.write_bytes(imagem)
    definir(caminho)
    for antiga in pasta.glob("tela-*.png"):
        if antiga != caminho:
            antiga.unlink(missing_ok=True)
