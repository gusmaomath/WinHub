"""Fundo transparente da barra: carrega a nossa DLL no Explorer (ver app/nativo/WinHubBarra.cpp).

O fundo fica invisível só enquanto este programa mantiver o evento aberto. A DLL fica no Explorer até ele
reiniciar, por isso é carregada de uma cópia na pasta dados, que as atualizações não precisam trocar.
"""
import ctypes
import hashlib
import shutil
import time
import uuid
from ctypes import wintypes as w

from nucleo.caminhos import RECURSOS

DLL = RECURSOS / "nativo" / "WinHubBarra.dll"
EVENTO = "Local\\WinHubBarraLigada"  # igual em todas as versões: a DLL já carregada continua atendendo
CLSID = uuid.UUID("7b1c4e2a-9d3f-4c61-a58e-2f1b6c0d9e47")
OCUPADA = "Outro programa que mexe na barra ainda está dentro do Explorer. Feche-o e reinicie o computador."
SEM_RESPOSTA = "Não consegui deixar a barra transparente. Reinicie o computador e ligue de novo."
TENTATIVAS, INTERVALO = 12, 5  # cerca de 1 minuto: logo depois de ligar o computador a barra pode demorar


class ExplorerCaiu(OSError):
    pass

_u = ctypes.WinDLL("user32")
_k = ctypes.WinDLL("kernel32")
_u.FindWindowW.restype = w.HWND
_u.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
_k.OpenEventW.restype = _k.CreateEventW.restype = w.HANDLE
_k.CloseHandle.argtypes = [w.HANDLE]


class GUID(ctypes.Structure):
    _fields_ = [("bytes", ctypes.c_ubyte * 16)]


def explorer():
    pid = w.DWORD()
    _u.GetWindowThreadProcessId(_u.FindWindowW("Shell_TrayWnd", None), ctypes.byref(pid))
    return pid.value


def _carregada(pid):
    marca = _k.OpenEventW(0x00100000, False, f"Local\\WinHubBarraCarregada-{pid}")
    if marca:
        _k.CloseHandle(marca)
    return bool(marca)


def _injetar(pid, pasta, registro):
    dados = DLL.read_bytes()
    copia = pasta / f"WinHubBarra-{hashlib.sha256(dados).hexdigest()[:8]}.dll"
    if not copia.is_file():
        shutil.copyfile(DLL, copia)
    for velha in pasta.glob("WinHubBarra-*.dll"):
        if velha != copia:
            try:
                velha.unlink()
            except OSError:
                pass  # ainda dentro do Explorer
    iniciar = ctypes.WinDLL("Windows.UI.Xaml.dll").InitializeXamlDiagnosticsEx
    iniciar.argtypes = [w.LPCWSTR, w.DWORD, w.LPCWSTR, w.LPCWSTR, GUID, w.LPCWSTR]
    iniciar.restype = ctypes.c_long
    clsid = GUID((ctypes.c_ubyte * 16)(*CLSID.bytes_le))
    for n in range(1, 60):
        r = iniciar(f"VisualDiagConnection{n}", pid, "", str(copia), clsid, f"{EVENTO}|{registro}") & 0xFFFFFFFF
        if r != 0x80070490:  # nome de conexão ocupado: tenta o próximo
            break
    if r:
        raise OSError(f"o Windows recusou a barra transparente (0x{r:08X})")


class Transparencia:
    """Liga e desliga. Chamar ajustar() de tempos em tempos: refaz tudo se o Explorer reiniciar."""

    def __init__(self, pasta, antes_de_carregar=lambda: None):
        self.pasta = pasta
        self.antes_de_carregar = antes_de_carregar
        self.evento = None
        self.pid = 0  # o Explorer em que está ligado ou sendo tentado
        self.quando = 0.0  # último carregamento de verdade
        self.falhas = 0
        self.proxima = 0.0
        self.erro = ""

    def ajustar(self, ligar):
        if not ligar:
            self.erro = ""
            return self.soltar()
        pid = explorer()
        if not pid:
            return
        if pid != self.pid:
            if self.pid and time.time() - self.quando < 60:
                # o Explorer caiu logo depois de carregar: não insiste, para não ficar em ciclo
                self.soltar()
                raise ExplorerCaiu("o Explorer reiniciou logo depois de carregar a barra transparente; ela foi desligada")
            self.soltar()
            self.pid = pid
        if self.evento or self.falhas >= TENTATIVAS or time.time() < self.proxima:
            return
        try:
            falha = self._tentar(pid)
        except OSError as erro:
            print(f"barra: {erro}", flush=True)
            falha = SEM_RESPOSTA
        if not falha:
            self.erro, self.falhas = "", 0
            self.evento = _k.CreateEventW(None, True, True, EVENTO)
            return
        self.falhas += 1
        self.proxima = time.time() + INTERVALO
        self.erro = falha if self.falhas >= TENTATIVAS or falha == OCUPADA else "Ainda não consegui; tentando de novo."

    def _tentar(self, pid):
        """Devolve "" quando a DLL está no Explorer e achou o fundo da barra."""
        self.pasta.mkdir(parents=True, exist_ok=True)
        registro = self.pasta / f"barra-{pid}.log"
        for velho in self.pasta.glob("barra-*.log"):
            if velho != registro:
                try:
                    velho.unlink()
                except OSError:
                    pass
        if not _carregada(pid):
            registro.unlink(missing_ok=True)
            self.antes_de_carregar()
            self.quando = time.time()
            _injetar(pid, self.pasta, registro)
        elif not registro.is_file():
            return SEM_RESPOSTA  # há uma DLL de outra instalação, que não nos atende
        for _ in range(30):  # a DLL responde em instantes
            texto = registro.read_text("utf-8", "replace") if registro.is_file() else ""
            if "sem acesso" in texto:
                return OCUPADA
            if "acompanhando a arvore:" in texto:
                if "acompanhando a arvore: 0" not in texto:
                    return OCUPADA
                if "fundo da barra encontrado" in texto:
                    return ""
            time.sleep(0.1)
        return SEM_RESPOSTA

    def soltar(self):
        """Fecha o evento: a DLL devolve o fundo em menos de um segundo."""
        if self.evento:
            _k.CloseHandle(self.evento)
            self.evento = None
        self.pid, self.falhas, self.proxima = 0, 0, 0.0
