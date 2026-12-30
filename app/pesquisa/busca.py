"""O que o lançador encontra: programas, arquivos das suas pastas, contas e a web."""
import json
import os
import re
import subprocess
import threading
import time
import unicodedata
import urllib.parse
import webbrowser
import winreg
from pathlib import Path

from pesquisa import calculadora
from nucleo import config
from nucleo import idioma

SEM_JANELA = 0x08000000
PULAR = {"node_modules", "__pycache__", "venv", "build", "dist", "target", "appdata", "$recycle.bin"}
LIMITE_ARQUIVOS = 60_000


def simples(texto):
    """Minúsculas e sem acento, para comparar."""
    return "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))


def pontos(termo, nome):
    """Quanto o nome combina com o termo (0 = nada). Os dois já vêm de simples()."""
    if nome == termo:
        return 100
    if nome.startswith(termo):
        return 80
    palavras = re.split(r"[\s\-_.()]+", nome)
    if any(p.startswith(termo) for p in palavras):
        return 60
    if len(termo) > 1 and "".join(p[0] for p in palavras if p).startswith(termo):
        return 50
    if termo in nome:
        return 40
    partes = termo.split()
    return 30 if len(partes) > 1 and all(p in nome for p in partes) else 0


def _pastas():
    chave = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
    nomes = ("Desktop", "Personal", "My Pictures", "{374DE290-123F-4565-9164-39C4925E467B}")
    achadas = []
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, chave) as k:
        for nome in nomes:
            try:
                p = Path(os.path.expandvars(winreg.QueryValueEx(k, nome)[0]))
            except OSError:
                continue
            if p.is_dir() and not any(p.is_relative_to(a) for a in achadas):
                achadas.append(p)
    return achadas


def _varrer():
    achados, fila = [], [(p, 0) for p in _pastas()]
    while fila and len(achados) < LIMITE_ARQUIVOS:
        pasta, nivel = fila.pop(0)
        try:
            with os.scandir(pasta) as itens:
                for i in itens:
                    if i.name.startswith((".", "~$")) or i.name.lower() in PULAR or i.name == "desktop.ini":
                        continue
                    eh_pasta = i.is_dir(follow_symlinks=False)
                    achados.append((simples(i.name), i.name, i.path, eh_pasta))
                    if eh_pasta and nivel < 5:
                        fila.append((i.path, nivel + 1))
        except OSError:
            continue
    return achados


def _programas():
    comando = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; @(Get-StartApps) | ConvertTo-Json -Compress"
    saida = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", comando], capture_output=True,
                           creationflags=SEM_JANELA, timeout=60, check=True).stdout
    return [(simples(a["Name"]), a["Name"], a["AppID"]) for a in json.loads(saida.decode("utf-8-sig"))]


# páginas das Configurações do Windows: (nome, endereço, outras palavras)
AJUSTES_DO_WINDOWS = (
    ("Tela e monitores", "ms-settings:display", "resolucao brilho escala"), ("Som", "ms-settings:sound", "volume audio"),
    ("Bluetooth", "ms-settings:bluetooth", "fone dispositivos"), ("Rede e internet", "ms-settings:network", "wifi ethernet"),
    ("Personalização", "ms-settings:personalization", "tema cores fundo"),
    ("Barra de tarefas", "ms-settings:taskbar", "icones"), ("Aplicativos instalados", "ms-settings:appsfeatures", "desinstalar programas"),
    ("Aplicativos de inicialização", "ms-settings:startupapps", "iniciar com o windows"),
    ("Windows Update", "ms-settings:windowsupdate", "atualizacao"), ("Armazenamento", "ms-settings:storagesense", "disco espaco"),
    ("Energia", "ms-settings:powersleep", "suspensao bateria"), ("Notificações", "ms-settings:notifications", "avisos"),
    ("Mouse", "ms-settings:mousetouchpad", "ponteiro"), ("Data e hora", "ms-settings:dateandtime", "fuso relogio"))
# (nome, comando, outras palavras, pede confirmação)
COMANDOS = (
    ("Bloquear o computador", ("rundll32.exe", "user32.dll,LockWorkStation"), "travar lock", False),
    ("Suspender", ("rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"), "dormir sleep", True),
    ("Sair da conta", ("shutdown.exe", "/l"), "logoff deslogar", True),
    ("Reiniciar o computador", ("shutdown.exe", "/r", "/t", "0"), "restart reboot", True),
    ("Desligar o computador", ("shutdown.exe", "/s", "/t", "0"), "shutdown", True))


def _do_windows(termo):
    """Comandos e ajustes cujo nome ou apelido começa com o que foi digitado."""
    if len(termo) < 3:
        return []
    def serve(nome, outras):
        nomes = [simples(n) for n in (nome, idioma.tr(nome))]
        return any(p.startswith(termo) for p in [*nomes, *" ".join(nomes).split(), *outras.split()])
    achados = [{"tipo": "sistema", "nome": n, "detalhe": "comando do Windows", "alvo": c, "confirmar": conf}
               for n, c, outras, conf in COMANDOS if serve(n, outras)]
    achados += [{"tipo": "ajuste", "nome": n, "detalhe": "Configurações do Windows", "alvo": a}
                for n, a, outras in AJUSTES_DO_WINDOWS if serve(n, outras)]
    return achados[:4]


class Busca:
    def __init__(self):
        self.programas, self.arquivos = [], []
        self.achados = {}  # chave -> resultado mostrado; a página só devolve a chave
        self.quando = 0.0
        self.lendo = threading.Lock()
        self.pronta = threading.Event()
        self.historico = config.DADOS / "uso.json"
        try:
            self.uso = json.loads(self.historico.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.uso = {}

    def atualizar(self):
        """Relê programas e arquivos em segundo plano, no máximo a cada 10 minutos."""
        if time.time() - self.quando < 600 or not self.lendo.acquire(blocking=False):
            return

        def ler():
            try:
                self.programas = _programas()
                self.pronta.set()
                self.arquivos = _varrer()
                self.quando = time.time()
            except Exception as erro:
                print(f"lançador: {erro}", flush=True)
            finally:
                self.lendo.release()

        threading.Thread(target=ler, daemon=True).start()

    def procurar(self, texto):
        texto = texto.strip()[:200]
        if not texto:
            usados = sorted((p for p in self.programas if p[2] in self.uso), key=lambda p: -self.uso[p[2]])[:6]
            return self._guardar([self._programa(p) for p in usados])
        lista = []
        conta = calculadora.calcular(texto)
        if conta is not None:
            lista.append({"tipo": "conta", "nome": conta, "detalhe": "Enter copia o resultado", "alvo": conta})
        termo = simples(texto)
        progs = [(pontos(termo, p[0]), p) for p in self.programas]
        progs = sorted((x for x in progs if x[0]),
                       key=lambda x: (-x[0] - min(self.uso.get(x[1][2], 0), 15), len(x[1][1])))
        lista += [self._programa(p) for _, p in progs[:6]]
        lista += _do_windows(termo)
        if len(termo) > 1:
            arqs = [(pontos(termo, a[0]), a) for a in self.arquivos]
            arqs = sorted((x for x in arqs if x[0]),
                          key=lambda x: (-x[0] - min(self.uso.get(x[1][2], 0), 15), len(x[1][1])))
            lista += [{"tipo": "pasta" if a[3] else "arquivo", "nome": a[1], "detalhe": str(Path(a[2]).parent),
                       "alvo": a[2]} for _, a in arqs[:5]]
        if re.fullmatch(r"(https?://)?[\w-]+(\.[\w-]+)*\.(com|br|org|net|io|dev|gg|app)(/\S*)?", texto):
            url = texto if "://" in texto else "https://" + texto
            lista.insert(0, {"tipo": "site", "nome": texto, "detalhe": "abrir no navegador", "alvo": url})
        url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(texto)
        lista.append({"tipo": "web", "nome": f"Pesquisar “{texto}” na web", "detalhe": "Google", "alvo": url})
        return self._guardar(lista)

    def _programa(self, p):
        return {"tipo": "programa", "nome": p[1], "detalhe": "programa", "alvo": p[2]}

    def _guardar(self, lista):
        self.achados = {str(n): item for n, item in enumerate(lista)}
        return [{"chave": c, "tipo": i["tipo"], "nome": i["nome"], "detalhe": i["detalhe"],
                 "confirmar": bool(i.get("confirmar"))} for c, i in self.achados.items()]

    def caminho_do_icone(self, chave):
        item = self.achados.get(chave)
        if not item or item["tipo"] not in ("programa", "arquivo", "pasta"):
            return ""
        return "shell:AppsFolder\\" + item["alvo"] if item["tipo"] == "programa" else item["alvo"]

    def abrir(self, chave):
        item = self.achados.get(chave)
        if not item:
            return
        tipo, alvo = item["tipo"], item["alvo"]
        if tipo == "conta":
            subprocess.run(["clip"], input=alvo.encode("ascii"), creationflags=SEM_JANELA, check=True)
            return
        if tipo == "sistema":
            subprocess.Popen(list(alvo), creationflags=SEM_JANELA)
            return
        if tipo == "ajuste":
            os.startfile(alvo)
            return
        if tipo == "programa":
            subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + alvo])
        elif tipo in ("web", "site"):
            webbrowser.open(alvo)
            return
        else:
            os.startfile(alvo)
        self.uso[alvo] = self.uso.get(alvo, 0) + 1
        self.historico.write_text(json.dumps(self.uso, ensure_ascii=False), encoding="utf-8")
