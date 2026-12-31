"""Uso do computador, direto do Windows (e da placa NVIDIA pelo nvidia-smi)."""
import ctypes
import shutil
import socket
import subprocess
import threading
import time
import winreg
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


class _Desempenho(ctypes.Structure):  # PERFORMANCE_INFORMATION
    _fields_ = [("cb", w.DWORD)] + [(n, ctypes.c_size_t) for n in (
        "commit", "limite", "pico", "fisica", "disponivel", "cache", "nucleo", "paginado", "nao_paginado", "pagina")] + [
        ("alcas", w.DWORD), ("processos", w.DWORD), ("linhas", w.DWORD)]


def processos():
    d = _Desempenho(cb=ctypes.sizeof(_Desempenho))
    return d.processos if ctypes.WinDLL("psapi").GetPerformanceInfo(ctypes.byref(d), d.cb) else None


class _Valor(ctypes.Structure):  # PDH_FMT_COUNTERVALUE, formato double
    _fields_ = [("estado", w.DWORD), ("valor", ctypes.c_double)]


class _Contadores:
    """Contadores de desempenho do Windows (os mesmos do Gerenciador de Tarefas), sem pedir administrador."""
    CAMINHOS = {"desempenho": r"\Processor Information(_Total)\% Processor Performance",
                "ocioso": r"\PhysicalDisk(_Total)\% Idle Time",
                "leitura": r"\PhysicalDisk(_Total)\Disk Read Bytes/sec",
                "gravacao": r"\PhysicalDisk(_Total)\Disk Write Bytes/sec"}

    def __init__(self):
        self.pdh = ctypes.WinDLL("pdh")
        self.consulta = ctypes.c_void_p()
        self.itens, self.quando, self.ultimo = {}, 0, {}
        if self.pdh.PdhOpenQueryW(None, None, ctypes.byref(self.consulta)):
            return
        for nome, caminho in self.CAMINHOS.items():
            c = ctypes.c_void_p()
            if not self.pdh.PdhAddEnglishCounterW(self.consulta, caminho, None, ctypes.byref(c)):
                self.itens[nome] = c
        self.pdh.PdhCollectQueryData(self.consulta)

    def ler(self):
        if time.monotonic() - self.quando >= 1:
            self.quando = time.monotonic()
            self.pdh.PdhCollectQueryData(self.consulta)
            for nome, c in self.itens.items():
                v = _Valor()
                # 0x200 = double; 0x8000 = sem teto de 100 (o processador em turbo passa disso)
                if not self.pdh.PdhGetFormattedCounterValue(c, 0x8200, None, ctypes.byref(v)) and v.estado in (0, 1):
                    self.ultimo[nome] = v.valor
        return self.ultimo


def clock_base():
    """MHz de fábrica do processador."""
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            return winreg.QueryValueEx(k, "~MHz")[0]
    except OSError:
        return None


def clock_da_memoria():
    """Velocidade configurada dos pentes (MT/s), lida da tabela SMBIOS."""
    tamanho = _k.GetSystemFirmwareTable(0x52534D42, 0, None, 0)  # 'RSMB'
    if not tamanho:
        return None
    dados = ctypes.create_string_buffer(tamanho)
    _k.GetSystemFirmwareTable(0x52534D42, 0, dados, tamanho)
    tabela, i, achadas = dados.raw[8:], 0, []
    while i + 4 <= len(tabela):
        tipo, comprimento = tabela[i], tabela[i + 1]
        if comprimento < 4 or tipo == 127:
            break
        if tipo == 17 and comprimento >= 0x17:
            nominal = int.from_bytes(tabela[i + 0x15:i + 0x17], "little")
            atual = int.from_bytes(tabela[i + 0x20:i + 0x22], "little") if comprimento >= 0x22 else 0
            if 0 < (atual or nominal) < 0xFFFF:
                achadas.append(atual or nominal)
        fim = tabela.find(b"\0\0", i + comprimento)  # os textos da estrutura terminam em dois zeros
        if fim < 0:
            break
        i = fim + 2
    return max(achadas, default=None)


def ping():
    """Milissegundos para abrir uma conexão com 1.1.1.1 (nada é enviado além do aperto de mão)."""
    inicio = time.perf_counter()
    with socket.create_connection(("1.1.1.1", 443), timeout=3):
        return round((time.perf_counter() - inicio) * 1000)


def placa_de_video():
    """Uso, temperatura, memória, consumo, clocks e ventoinha, ou None sem placa NVIDIA."""
    if not shutil.which("nvidia-smi"):
        return None
    saida = subprocess.run(
        ["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu,memory.used,memory.total,"
                       "power.draw,clocks.gr,clocks.mem,fan.speed",
         "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5, creationflags=0x08000000).stdout
    def numero(x):  # o que a placa não mede vem como "[N/A]"
        try:
            return float(x)
        except ValueError:
            return None

    uso, graus, usada, total, watts, clock, clock_mem, vento = (numero(x) for x in saida.splitlines()[0].split(","))
    inteiro = lambda v: None if v is None else round(v)
    return {"uso": round(uso), "temperatura": round(graus), "usada": round(usada / 1024, 1),
            "total": round(total / 1024, 1), "watts": inteiro(watts), "clock": inteiro(clock),
            "clock_mem": inteiro(clock_mem), "ventoinha": inteiro(vento)}


class Medidor:
    def __init__(self):
        self.anterior = _tempos()
        self.cpu = 0.0
        self.rede = (time.monotonic(), _rede(), 0, 0)
        self.trava = threading.Lock()
        self.contadores = _Contadores()
        self.base, self.memoria_mhz = clock_base(), clock_da_memoria()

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
            c = dict(self.contadores.ler())
        m = _Memoria()
        m.tamanho = ctypes.sizeof(m)
        _k.GlobalMemoryStatusEx(ctypes.byref(m))
        gb = 1024 ** 3
        disco = shutil.disk_usage("C:\\")
        energia = _Energia()
        _k.GetSystemPowerStatus(ctypes.byref(energia))
        return {"cpu": round(self.cpu), "memoria": m.carga,
                "cpu_mhz": round(self.base * c["desempenho"] / 100) if self.base and "desempenho" in c else None,
                "memoria_mhz": self.memoria_mhz, "processos": processos(),
                "disco_atividade": round(max(0, min(100, 100 - c["ocioso"]))) if "ocioso" in c else None,
                "leitura": int(c["leitura"]) if "leitura" in c else None,
                "gravacao": int(c["gravacao"]) if "gravacao" in c else None,
                "usada": round((m.total - m.livre) / gb, 1), "total": round(m.total / gb, 1),
                "disco": round(100 * disco.used / disco.total), "lixeira": lixeira(), "disco_livre": round(disco.free / gb),
                "desce": int(self.rede[2]), "sobe": int(self.rede[3]),
                "ligado": int(_k.GetTickCount64() // 1000),
                "bateria": None if energia.bandeira & 128 or energia.carga > 100 else energia.carga}
