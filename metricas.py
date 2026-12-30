"""Uso do computador, direto do Windows (e da placa NVIDIA pelo nvidia-smi)."""
import ctypes
import shutil
import subprocess
import threading
import time
from ctypes import wintypes as w

_k = ctypes.WinDLL("kernel32")
_ip = ctypes.WinDLL("iphlpapi")
_k.GetTickCount64.restype = ctypes.c_ulonglong


class _Memoria(ctypes.Structure):
    _fields_ = [("tamanho", w.DWORD), ("carga", w.DWORD)] + [(n, ctypes.c_ulonglong) for n in (
        "total", "livre", "pagina", "pagina_livre", "virtual", "virtual_livre", "extra")]


class _Placa(ctypes.Structure):  # MIB_IFROW
    _fields_ = [("nome", w.WCHAR * 256), ("indice", w.DWORD), ("tipo", w.DWORD), ("mtu", w.DWORD),
                ("velocidade", w.DWORD), ("tam_fisico", w.DWORD), ("fisico", ctypes.c_ubyte * 8), ("admin", w.DWORD),
                ("estado", w.DWORD), ("mudou", w.DWORD), ("entrada", w.DWORD)] + \
               [(f"e{n}", w.DWORD) for n in range(5)] + [("saida", w.DWORD)] + \
               [(f"s{n}", w.DWORD) for n in range(5)] + [("tam_texto", w.DWORD), ("texto", ctypes.c_ubyte * 256)]


class _Energia(ctypes.Structure):
    _fields_ = [("ac", ctypes.c_byte), ("bandeira", ctypes.c_ubyte), ("carga", ctypes.c_ubyte), ("reservado", ctypes.c_byte),
                ("resta", w.DWORD), ("cheia", w.DWORD)]


def _tempos():
    ocioso, nucleo, usuario = w.FILETIME(), w.FILETIME(), w.FILETIME()
    _k.GetSystemTimes(ctypes.byref(ocioso), ctypes.byref(nucleo), ctypes.byref(usuario))
    valor = lambda t: (t.dwHighDateTime << 32) | t.dwLowDateTime
    return valor(ocioso), valor(nucleo) + valor(usuario)  # o tempo de núcleo já inclui o ocioso


def _rede():
    """Bytes recebidos e enviados por placa física ligada."""
    tamanho = w.ULONG(0)
    _ip.GetIfTable(None, ctypes.byref(tamanho), False)
    dados = ctypes.create_string_buffer(tamanho.value)
    if _ip.GetIfTable(dados, ctypes.byref(tamanho), False):
        return {}
    total = w.DWORD.from_buffer(dados).value
    linhas = (_Placa * total).from_buffer(dados, ctypes.sizeof(w.DWORD))
    vistas, saida = set(), {}
    for p in linhas:
        # cabo (6) ou wi-fi (71), ligado; filtros repetem os mesmos contadores com o mesmo endereço
        chave = (bytes(p.fisico), p.entrada, p.saida)
        if p.tipo in (6, 71) and p.estado >= 4 and chave not in vistas:
            vistas.add(chave)
            saida[p.indice] = (p.entrada, p.saida)
    return saida


class _Lixeira(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint32), ("bytes", ctypes.c_int64), ("itens", ctypes.c_int64)]


def lixeira():
    """Quantos arquivos e quanto espaço estão na lixeira (todos os discos)."""
    dados = _Lixeira(cbSize=ctypes.sizeof(_Lixeira))
    if ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(dados)) != 0:
        return None
    return {"itens": dados.itens, "gb": round(dados.bytes / 2 ** 30, 2)}


def placa_de_video():
    """(uso %, temperatura, memória usada GB, total GB) ou None sem placa NVIDIA."""
    if not shutil.which("nvidia-smi"):
        return None
    saida = subprocess.run(
        ["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu,memory.used,memory.total",
         "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5, creationflags=0x08000000).stdout
    uso, graus, usada, total = (float(x) for x in saida.splitlines()[0].split(","))
    return {"uso": round(uso), "temperatura": round(graus), "usada": round(usada / 1024, 1), "total": round(total / 1024, 1)}


class Medidor:
    def __init__(self):
        self.anterior = _tempos()
        self.cpu = 0.0
        self.rede = (time.monotonic(), _rede(), 0, 0)
        self.trava = threading.Lock()

    def ler(self):
        with self.trava:
            ocioso, total = _tempos()
            d_total = total - self.anterior[1]
            if d_total > 2_000_000:  # pelo menos ~0,2 s de tempo somado, senão repete o último
                self.cpu = max(0.0, min(100.0, 100 * (1 - (ocioso - self.anterior[0]) / d_total)))
                self.anterior = ocioso, total
            agora, antes = time.monotonic(), self.rede
            if agora - antes[0] >= 1:
                atual = _rede()
                desce = sum((atual[i][0] - v[0]) % 2 ** 32 for i, v in antes[1].items() if i in atual)
                sobe = sum((atual[i][1] - v[1]) % 2 ** 32 for i, v in antes[1].items() if i in atual)
                self.rede = (agora, atual, desce / (agora - antes[0]), sobe / (agora - antes[0]))
        m = _Memoria()
        m.tamanho = ctypes.sizeof(m)
        _k.GlobalMemoryStatusEx(ctypes.byref(m))
        gb = 1024 ** 3
        disco = shutil.disk_usage("C:\\")
        energia = _Energia()
        _k.GetSystemPowerStatus(ctypes.byref(energia))
        return {"cpu": round(self.cpu), "memoria": m.carga,
                "usada": round((m.total - m.livre) / gb, 1), "total": round(m.total / gb, 1),
                "disco": round(100 * disco.used / disco.total), "lixeira": lixeira(), "disco_livre": round(disco.free / gb),
                "desce": int(self.rede[2]), "sobe": int(self.rede[3]),
                "ligado": int(_k.GetTickCount64() // 1000),
                "bateria": None if energia.bandeira & 128 or energia.carga > 100 else energia.carga}
