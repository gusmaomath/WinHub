"""Barra de tarefas: opacidade e cor (efeito) e as opções de comportamento do próprio Windows.

No Windows 11 o fundo da barra é desenhado por uma camada do Explorer que fica por cima do efeito
antigo de composição: a cor aparece fraca e "transparente"/"desfoque" não têm efeito. Não injetamos
código no Explorer. A opacidade da barra inteira funciona.
"""
import ctypes
import threading
import time
import winreg
from ctypes import wintypes as w

from area import barra_nativa, desktop
from nucleo.config import DADOS

_u = ctypes.WinDLL("user32")
_shell = ctypes.WinDLL("shell32")
_gdi = ctypes.WinDLL("gdi32")
_gdi.CreateRoundRectRgn.restype = w.HRGN
_u.SetWindowRgn.argtypes = [w.HWND, w.HRGN, w.BOOL]
_u.GetWindowRect.argtypes = [w.HWND, ctypes.POINTER(w.RECT)]
_u.GetCursorPos.argtypes = [ctypes.POINTER(w.POINT)]
_u.FindWindowExW.restype, _u.FindWindowExW.argtypes = w.HWND, [w.HWND, w.HWND, w.LPCWSTR, w.LPCWSTR]
_u.FindWindowW.restype, _u.FindWindowW.argtypes = w.HWND, [w.LPCWSTR, w.LPCWSTR]
_u.GetWindowLongPtrW.restype, _u.GetWindowLongPtrW.argtypes = ctypes.c_ssize_t, [w.HWND, ctypes.c_int]
_u.SetWindowLongPtrW.argtypes = [w.HWND, ctypes.c_int, ctypes.c_ssize_t]
_u.SetLayeredWindowAttributes.argtypes = [w.HWND, w.DWORD, w.BYTE, w.DWORD]
_u.MonitorFromWindow.restype, _u.MonitorFromWindow.argtypes = w.HMONITOR, [w.HWND, w.DWORD]
_u.SendMessageTimeoutW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPCWSTR, w.UINT, w.UINT, ctypes.c_void_p]

AVANCADO = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced"
# opção -> (chave, nome no registro, valor padrão do Windows, valores aceitos)
OPCOES = {
    "alinhamento": (AVANCADO, "TaskbarAl", 1, (0, 1)),
    "pesquisa": (r"Software\Microsoft\Windows\CurrentVersion\Search", "SearchboxTaskbarMode", 2, (0, 1, 2, 3)),
    "visao_tarefas": (AVANCADO, "ShowTaskViewButton", 1, (0, 1)),
    "segundos": (AVANCADO, "ShowSecondsInSystemClock", 0, (0, 1)),
    "todos_monitores": (AVANCADO, "MMTaskbarEnabled", 1, (0, 1)),
    "agrupar": (AVANCADO, "TaskbarGlomLevel", 0, (0, 1, 2)),
    "botoes_monitores": (AVANCADO, "MMTaskbarMode", 0, (0, 1, 2)),
    "avisos": (AVANCADO, "TaskbarBadges", 1, (0, 1)),
    "piscar": (AVANCADO, "TaskbarFlashing", 1, (0, 1)),
    "mostrar_area": (AVANCADO, "TaskbarSd", 1, (0, 1)),
    "finalizar": (AVANCADO + r"\TaskbarDeveloperSettings", "TaskbarEndTask", 0, (0, 1)),
    "cor_destaque": (r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "ColorPrevalence", 0, (0, 1)),
    "tema_claro": (r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "SystemUsesLightTheme", 0, (0, 1)),
    "transparencia": (r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "EnableTransparency", 1, (0, 1)),
}
class _Accent(ctypes.Structure):
    _fields_ = [("estado", ctypes.c_int), ("bandeiras", ctypes.c_int), ("cor", ctypes.c_uint), ("animacao", ctypes.c_int)]


class _Composicao(ctypes.Structure):
    _fields_ = [("atributo", ctypes.c_int), ("dados", ctypes.c_void_p), ("tamanho", ctypes.c_size_t)]


class _AppBar(ctypes.Structure):
    _fields_ = [("tamanho", w.DWORD), ("janela", w.HWND), ("mensagem", w.UINT), ("borda", w.UINT), ("rc", w.RECT),
                ("parametro", w.LPARAM)]


_u.SetWindowCompositionAttribute.argtypes = [w.HWND, ctypes.POINTER(_Composicao)]
_shell.SHAppBarMessage.restype = ctypes.c_size_t


def barras():
    principal = _u.FindWindowW("Shell_TrayWnd", None)
    achadas, h = [principal] if principal else [], None
    while h := _u.FindWindowExW(None, h, "Shell_SecondaryTrayWnd", None):
        achadas.append(h)
    return achadas


def _cor(hwnd, cor, forca):
    if forca:
        r, g, b = (int(cor[i:i + 2], 16) for i in (1, 3, 5))
        accent = _Accent(2, 2, (round(forca * 2.55) << 24) | (b << 16) | (g << 8) | r, 0)
    else:
        accent = _Accent(0, 0, 0, 0)
    dados = _Composicao(19, ctypes.cast(ctypes.byref(accent), ctypes.c_void_p), ctypes.sizeof(accent))
    _u.SetWindowCompositionAttribute(hwnd, ctypes.byref(dados))


def _opacidade(hwnd, porcento):
    estilo = _u.GetWindowLongPtrW(hwnd, -20)
    if porcento < 100:
        _u.SetWindowLongPtrW(hwnd, -20, estilo | 0x80000)
        _u.SetLayeredWindowAttributes(hwnd, 0, round(porcento * 2.55), 2)
    elif estilo & 0x80000:
        _u.SetLayeredWindowAttributes(hwnd, 0, 255, 2)
        _u.SetWindowLongPtrW(hwnd, -20, estilo & ~0x80000)


def comportamento():
    """O que está valendo agora no Windows."""
    valores = {}
    for nome, (chave, valor, padrao, _) in OPCOES.items():
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, chave) as k:
                valores[nome] = winreg.QueryValueEx(k, valor)[0]
        except OSError:
            valores[nome] = padrao
    dados = _AppBar(ctypes.sizeof(_AppBar))
    valores["ocultar"] = _shell.SHAppBarMessage(4, ctypes.byref(dados)) & 1
    return valores


def definir(nome, novo):
    novo = int(novo)
    if nome == "ocultar":
        dados = _AppBar(ctypes.sizeof(_AppBar))
        dados.janela = _u.FindWindowW("Shell_TrayWnd", None)
        atual = _shell.SHAppBarMessage(4, ctypes.byref(dados))
        dados.parametro = (atual | 1) if novo else (atual & ~1)
        _shell.SHAppBarMessage(10, ctypes.byref(dados))
        return
    chave, valor, _, aceitos = OPCOES[nome]
    if novo not in aceitos:
        raise ValueError("valor inválido")
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, chave) as k:
            winreg.SetValueEx(k, valor, 0, winreg.REG_DWORD, novo)
    except OSError:
        raise ValueError("o Windows não deixou mudar esta opção; use Configurações > Barra de tarefas")
    # avisa o Explorer para reler, sem reiniciar
    assunto = "ImmersiveColorSet" if chave.endswith("Personalize") else "TraySettings"
    _u.SendMessageTimeoutW(0xFFFF, 0x001A, 0, assunto, 2, 1000, None)


def _forma(hwnd, raio, margem_x, margem_y):
    """Recorta a barra: cantos redondos e folga nas bordas. Tudo zero devolve a barra inteira."""
    if not (raio or margem_x or margem_y):
        _u.SetWindowRgn(hwnd, None, True)
        return
    r = w.RECT()
    _u.GetWindowRect(hwnd, ctypes.byref(r))
    largura, altura = r.right - r.left, r.bottom - r.top
    margem_x = min(margem_x, largura // 3)
    regiao = _gdi.CreateRoundRectRgn(margem_x, margem_y, largura - margem_x + 1, altura - margem_y + 1,
                                     raio * 2, raio * 2)
    _u.SetWindowRgn(hwnd, regiao, True)  # o Windows passa a ser o dono da região


def _cursor_em(hwnd):
    ponto, r = w.POINT(), w.RECT()
    _u.GetCursorPos(ctypes.byref(ponto))
    _u.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left <= ponto.x < r.right and r.top <= ponto.y < r.bottom


class Barra:
    def __init__(self, config):
        self.config = config
        self.saindo = threading.Event()
        self.feito = {}  # (barra, o que) -> valor que pusemos, para não repetir e para devolver como estava
        self.cobertos = set()
        self.ver = (None, 0)  # ("area" ou "janela", até quando): mostra o que está sendo ajustado
        self.trava = threading.Lock()
        self.nativa = barra_nativa.Transparencia(DADOS / "barra", lambda: self._injetando(True))
        self.aviso = ""

    def _injetando(self, sim):
        if bool(self.config.dados.get("barra_injetando")) != sim:
            self.config.dados["barra_injetando"] = sim
            self.config.salvar()

    def _transparencia(self, ligar):
        """Devolve True se o fundo está por conta da nossa DLL."""
        try:
            self.nativa.ajustar(ligar)
        except barra_nativa.ExplorerCaiu as erro:
            print(f"barra: {erro}", flush=True)
            self.aviso = str(erro)
            self.config.dados["barra"]["transparente"] = False
            self.config.salvar()
            ligar = False
        else:
            if ligar:
                self.aviso = self.nativa.erro
        if not ligar or time.time() - self.nativa.quando >= 30:
            self._injetando(False)  # passou do período arriscado
        return ligar

    def iniciar(self):
        if self.config.dados.get("barra_injetando"):  # fechou no meio do carregamento: não tenta de novo sozinho
            self.config.dados["barra"]["transparente"] = False
            self.aviso = "A barra transparente foi desligada porque algo fechou logo depois de ligá-la."
            self._injetando(False)
        if self.config.dados.get("barra_mudada"):  # o programa fechou de repente: devolve a barra
            for hwnd in barras():
                _opacidade(hwnd, 100)
                _cor(hwnd, "#000000", 0)
                _forma(hwnd, 0, 0, 0)
            self._marcar(False)
        threading.Thread(target=self._vigiar, daemon=True).start()

    def _marcar(self, mudada):
        if bool(self.config.dados.get("barra_mudada")) != mudada:
            self.config.dados["barra_mudada"] = mudada
            self.config.salvar()

    def _por(self, hwnd, o_que, valor, normal, fazer):
        """Só mexe quando muda, e só desfaz o que nós mesmos fizemos."""
        antes = self.feito.get((hwnd, o_que))
        if valor == antes or (antes is None and valor == normal):
            return
        fazer()
        if valor == normal:
            self.feito.pop((hwnd, o_que), None)
        else:
            self.feito[(hwnd, o_que)] = valor

    def aplicar(self, olhar_janelas=True):
        with self.trava:
            ajustes = self.config.dados["barra"]
            ligada = ajustes["ligado"] and not self.saindo.is_set()
            if self._transparencia(bool(ligada and ajustes.get("transparente"))) or not ligada:
                return self._restaurar()
            if olhar_janelas:
                self.cobertos = desktop.monitores_cobertos()
            for hwnd in barras():
                info = desktop._info(_u.MonitorFromWindow(hwnd, 2))
                # enquanto a pessoa mexe numa das seções, a barra mostra essa, haja ou não janela maximizada
                onde, ate = self.ver
                e = ajustes[onde if time.monotonic() < ate else "janela" if info.nome in self.cobertos else "area"]
                opacidade = e["opacidade"]
                if ajustes.get("passar") and _cursor_em(hwnd):
                    opacidade = ajustes["passar"]
                cor = (e["cor"], e["forca"]) if e["forca"] else None
                forma = (e.get("raio", 0), e.get("margem_x", 0), e.get("margem_y", 0))
                # o Explorer costuma redesenhar a cor sozinho: repete enquanto houver
                if cor:
                    self.feito.pop((hwnd, "cor"), None)
                self._por(hwnd, "cor", cor, None, lambda: _cor(hwnd, e["cor"], e["forca"]))
                self._por(hwnd, "opacidade", opacidade, 100, lambda: _opacidade(hwnd, opacidade))
                r = w.RECT()
                _u.GetWindowRect(hwnd, ctypes.byref(r))  # mudou a resolução, o recorte é refeito
                chave = (*forma, r.right - r.left) if any(forma) else None
                self._por(hwnd, "forma", chave, None, lambda: _forma(hwnd, *forma))
            self._marcar(bool(self.feito))

    def _restaurar(self):
        for hwnd, o_que in list(self.feito):
            if o_que == "cor":
                _cor(hwnd, "#000000", 0)
            elif o_que == "opacidade":
                _opacidade(hwnd, 100)
            else:
                _forma(hwnd, 0, 0, 0)
        self.feito.clear()
        self._marcar(False)

    def parar(self):
        self.saindo.set()
        with self.trava:
            self.nativa.soltar()
            self._injetando(False)
            self._restaurar()

    def _vigiar(self):
        volta = 0
        while not self.saindo.wait(0.12):
            volta += 1
            try:
                ajustes = self.config.dados["barra"]
                # o mouse é olhado a cada volta; as janelas maximizadas, a cada 0,6 s
                if self.ver[1] and time.monotonic() >= self.ver[1]:  # acabou a amostra: volta à regra
                    self.ver = (None, 0)
                    self.aplicar()
                if (ajustes["ligado"] and (ajustes.get("passar") or volta % 5 == 0)) or (self.feito and volta % 5 == 0):
                    self.aplicar(olhar_janelas=volta % 5 == 0)
            except Exception as erro:  # um defeito aqui não derruba o resto do programa
                print(f"barra: {erro}", flush=True)
