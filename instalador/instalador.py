"""Instalador padrão "Meia-noite": por usuário, sem pedir administrador, em um .exe só.

Não edite este arquivo para cada programa: o que muda fica em app.json.

Sem opções: assistente em cinco etapas, no modo claro ou escuro do Windows.
--atualizar [--bandeja]  troca os arquivos sem perguntar e reabre (chamado pelo próprio programa)
--silencioso             instala sem janela, sem atalhos e sem iniciar com o Windows
<ID>_TESTE=<pasta>       instala nessa pasta sem atalhos, registro nem abrir o programa
<ID>_TEMA=claro|escuro   força o modo (para conferir os dois)
"""
import ctypes
import json
import os
import subprocess
import sys
import threading
import time
import tkinter as tk
import winreg
import zipfile
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk

RECURSOS = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
APP = json.loads((RECURSOS / "app.json").read_text(encoding="utf-8-sig"))
NOME, ID, EXE = APP["nome"], APP["id"], APP["exe"]
TESTE = os.environ.get(ID.upper() + "_TESTE", "")
DESTINO = Path(TESTE) if TESTE else Path(os.environ["LOCALAPPDATA"]) / "Programs" / NOME
PACOTE = RECURSOS / "app.zip"
SEM_JANELA = 0x08000000
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
DESINSTALAR = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{ID}"
ERROS = (OSError, zipfile.BadZipFile, subprocess.SubprocessError)
PASSOS = ("Boas-vindas", "Termos de uso", "Opções", "Instalação", "Concluído")

# as mesmas cores de tokens.css
PALETAS = {
    "escuro": dict(canvas="#070a1c", superficie="#0a0e22", elevado="#161b38", encaixe="#0e1229", borda="#222744",
                   tinta="#f3f1eb", fraca="#8e8f9a", apagada="#5e6172", destaque_texto="#5de0d4", veu="#1a1e36"),
    "claro": dict(canvas="#faf9f6", superficie="#ffffff", elevado="#f4f3ef", encaixe="#fafaf8", borda="#e5e4de",
                  tinta="#07091a", fraca="#6a6e7e", apagada="#9a9da9", destaque_texto="#006b60", veu="#ecebe6"),
}
DESTAQUE, SOBRE_DESTAQUE, BRASA = "#00a799", "#07091a", "#ff5b35"


def modo():
    forcado = os.environ.get(ID.upper() + "_TEMA")
    if forcado in PALETAS:
        return forcado
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return "claro" if winreg.QueryValueEx(k, "AppsUseLightTheme")[0] else "escuro"
    except OSError:
        return "escuro"


def versao():
    try:
        return json.loads((RECURSOS / "versao.json").read_text(encoding="utf-8-sig"))["versao"]
    except (OSError, ValueError, KeyError):
        return "0.0.0"


def aberto():
    if TESTE:
        return False
    saida = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {EXE}", "/NH"], capture_output=True,
                           creationflags=SEM_JANELA).stdout
    return EXE.encode() in saida


def unico():
    """Só um instalador por vez. Dois juntos brigam pelos arquivos do programa já reaberto."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    trava = k.CreateMutexW(None, False, rf"Local\{ID}-instalador")  # vale enquanto este processo existir
    return bool(trava) and ctypes.get_last_error() != 183  # 183: já existia


def atalho(pasta_especial, exe):
    """Os caminhos vão por variáveis, sem montar texto de comando."""
    comando = ("$p=Join-Path ([Environment]::GetFolderPath($env:MN_PASTA)) $env:MN_NOME;"
               "$a=(New-Object -ComObject WScript.Shell).CreateShortcut($p);"
               "$a.TargetPath=$env:MN_EXE;$a.WorkingDirectory=Split-Path $env:MN_EXE;$a.Save()")
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", comando], check=True,
                   env={**os.environ, "MN_PASTA": pasta_especial, "MN_EXE": str(exe), "MN_NOME": NOME + ".lnk"},
                   creationflags=SEM_JANELA)


def registrar(exe):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, DESINSTALAR) as k:
        for nome, valor in (("DisplayName", NOME), ("DisplayIcon", str(exe)), ("DisplayVersion", versao()),
                            ("InstallLocation", str(DESTINO)), ("UninstallString", f'"{exe}" --remover')):
            winreg.SetValueEx(k, nome, 0, winreg.REG_SZ, valor)


def limpar_sobras(novos):
    """Apaga de _internal o que a versão anterior tinha e esta não tem. Só depois de extrair tudo."""
    for a in (DESTINO / "_internal").rglob("*"):
        if a.is_file() and a.relative_to(DESTINO).as_posix().lower() not in novos:
            try:
                a.unlink()
            except OSError:
                pass  # arquivo em uso fica para a próxima atualização


def instalar(progresso):
    """A pasta dados de uma instalação anterior não vem no pacote e é mantida."""
    DESTINO.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(PACOTE) as z:
        itens = z.infolist()
        for n, item in enumerate(itens, 1):
            z.extract(item, DESTINO)
            progresso(100 * n / len(itens))
    limpar_sobras({i.filename.replace("\\", "/").lower() for i in itens})
    exe = DESTINO / EXE
    if not TESTE:
        registrar(exe)
    return exe


def definir_inicio(exe, ligado):
    """Desmarcar a caixa também vale: tira a entrada que existia."""
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as k:
        if ligado:
            winreg.SetValueEx(k, ID, 0, winreg.REG_SZ, f'"{exe}" --bandeja')
        else:
            try:
                winreg.DeleteValue(k, ID)
            except FileNotFoundError:
                pass


def ja_inicia():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as k:
            winreg.QueryValueEx(k, ID)
        return True
    except OSError:
        return False


def criar_atalhos(exe, area, com_windows):
    if TESTE:
        return
    atalho("Programs", exe)
    if area:
        atalho("Desktop", exe)
    definir_inicio(exe, com_windows)


def abrir_programa(exe, bandeja):
    os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"  # o programa não usa a pasta temporária daqui
    subprocess.Popen([str(exe)] + (["--bandeja"] if bandeja else []), cwd=str(exe.parent))


def em_segundo_plano(janela, trabalho, progresso, fim):
    """Roda o trabalho fora da tela e avisa a tela do andamento e do resultado."""
    estado = {"valor": 0, "fim": None}

    def trabalhar():
        try:
            estado["fim"] = trabalho(lambda v: estado.update(valor=v)), None
        except ERROS as erro:
            estado["fim"] = None, erro

    def acompanhar():
        progresso(estado["valor"])
        if estado["fim"] is None:
            return janela.after(100, acompanhar)
        fim(*estado["fim"])

    threading.Thread(target=trabalhar, daemon=True).start()
    acompanhar()


# ---------- aparência ----------

class Janela:
    """Uma janela Tk já vestida com a paleta."""

    def __init__(self, titulo, largura, altura):
        self.janela = janela = tk.Tk()
        self.c = c = PALETAS[modo()]
        s = janela.winfo_fpixels("1i") / 96
        self.px = px = lambda v: round(v * s)
        self.fonte = "Segoe UI Variable Text" if "Segoe UI Variable Text" in self.familias() else "Segoe UI"
        janela.title(titulo)
        janela.resizable(False, False)
        janela.geometry(f"{px(largura)}x{px(altura)}+{(janela.winfo_screenwidth() - px(largura)) // 2}"
                        f"+{(janela.winfo_screenheight() - px(altura)) // 3}")
        janela.configure(bg=c["superficie"])
        try:
            janela.iconbitmap(default=str(RECURSOS / APP.get("icone", "app.ico")))
        except tk.TclError:
            pass
        self.barra_de_titulo()
        self.estilos()

    def familias(self):
        from tkinter import font
        return set(font.families(self.janela))

    def barra_de_titulo(self):
        self.janela.update_idletasks()
        valor = ctypes.c_int(modo() == "escuro")
        hwnd = ctypes.windll.user32.GetParent(self.janela.winfo_id())
        ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), 20, ctypes.byref(valor), 4)

    def estilos(self):
        c, px = self.c, self.px
        e = ttk.Style(self.janela)
        e.theme_use("clam")  # o tema nativo do Windows ignora cores
        plano = dict(bordercolor=c["borda"], lightcolor=c["elevado"], darkcolor=c["elevado"], focuscolor=DESTAQUE)
        e.configure("TButton", font=(self.fonte, 9), padding=(px(14), px(5)), background=c["elevado"],
                    foreground=c["tinta"], relief="flat", **plano)
        e.map("TButton", background=[("disabled", c["superficie"]), ("active", c["veu"])],
              foreground=[("disabled", c["apagada"])])
        e.configure("Destaque.TButton", background=DESTAQUE, foreground=SOBRE_DESTAQUE,
                    bordercolor=DESTAQUE, lightcolor=DESTAQUE, darkcolor=DESTAQUE)
        e.map("Destaque.TButton", background=[("disabled", c["elevado"]), ("active", "#12bcae")],
              bordercolor=[("disabled", c["borda"])], lightcolor=[("disabled", c["elevado"])],
              darkcolor=[("disabled", c["elevado"])])
        e.configure("Horizontal.TProgressbar", background=DESTAQUE, troughcolor=c["veu"], bordercolor=c["veu"],
                    lightcolor=DESTAQUE, darkcolor=DESTAQUE, thickness=px(8))
        e.configure("Vertical.TScrollbar", background=c["elevado"], troughcolor=c["encaixe"], arrowcolor=c["fraca"],
                    **{k: v for k, v in plano.items() if k != "focuscolor"})

    def texto(self, pai, texto, linhas):
        c = self.c
        quadro = tk.Frame(pai, bg=c["borda"], padx=1, pady=1)
        barra = ttk.Scrollbar(quadro)
        barra.pack(side="right", fill="y")
        t = tk.Text(quadro, wrap="word", height=linhas, width=10, relief="flat", bg=c["encaixe"], fg=c["tinta"],
                    font=(self.fonte, 9), padx=self.px(10), pady=self.px(8), yscrollcommand=barra.set,
                    highlightthickness=0)
        t.insert("1.0", texto)
        t.config(state="disabled")
        t.pack(side="left", fill="both", expand=True)
        barra.config(command=t.yview)
        return quadro


class Interruptor(tk.Frame):
    """Liga/desliga como o do programa; funciona com o mouse e com a barra de espaço."""

    def __init__(self, dono, pai, texto, variavel, ao_mudar=None):
        c, px = dono.c, dono.px
        super().__init__(pai, bg=c["superficie"])
        self.variavel, self.ao_mudar, self.c, self.px = variavel, ao_mudar, c, px
        self.chave = tk.Canvas(self, width=px(34), height=px(20), bg=c["superficie"], takefocus=1,
                               highlightthickness=1, highlightbackground=c["superficie"], highlightcolor=DESTAQUE)
        self.chave.pack(side="left")
        rotulo = tk.Label(self, text=texto, bg=c["superficie"], fg=c["tinta"], font=(dono.fonte, 10))
        rotulo.pack(side="left", padx=(px(10), 0))
        for alvo in (self.chave, rotulo):
            alvo.bind("<Button-1>", self.virar)
        self.chave.bind("<space>", self.virar)
        self.desenhar()

    def desenhar(self):
        ligado, px = self.variavel.get(), self.px
        self.chave.delete("all")
        self.chave.create_line(px(10), px(11), px(26), px(11), width=px(17), capstyle="round",
                               fill=DESTAQUE if ligado else self.c["borda"])
        x = px(26 if ligado else 10)
        self.chave.create_oval(x - px(6), px(5), x + px(6), px(17), fill="#ffffff", outline="")

    def virar(self, _=None):
        self.variavel.set(not self.variavel.get())
        self.desenhar()
        if self.ao_mudar:
            self.ao_mudar()


class Assistente(Janela):
    def __init__(self):
        super().__init__(f"Instalação do {NOME}", 700, 470)
        janela, c, px = self.janela, self.c, self.px
        self.aceito = tk.BooleanVar(value=False)
        self.area = tk.BooleanVar(value=True)
        self.iniciar = tk.BooleanVar(value=ja_inicia())
        self.abrir = tk.BooleanVar(value=True)
        self.passo, self.exe, self.instalando = 0, None, False

        self.lateral = tk.Canvas(janela, width=px(200), bg=c["canvas"], highlightthickness=0)
        self.lateral.pack(side="left", fill="y")
        tk.Frame(janela, width=1, bg=c["veu"]).pack(side="left", fill="y")
        direita = tk.Frame(janela, bg=c["superficie"])
        direita.pack(side="left", fill="both", expand=True)
        rodape = tk.Frame(direita, bg=c["superficie"], padx=px(20), pady=px(14))
        rodape.pack(side="bottom", fill="x")
        tk.Frame(direita, height=1, bg=c["veu"]).pack(side="bottom", fill="x")
        self.cancelar = ttk.Button(rodape, text="Cancelar", command=self.fechar)
        self.cancelar.pack(side="left")
        self.avancar = ttk.Button(rodape, command=self.seguir, style="Destaque.TButton")
        self.avancar.pack(side="right")
        self.voltar = ttk.Button(rodape, text="Voltar", command=lambda: self.mostrar(self.passo - 1))
        self.voltar.pack(side="right", padx=px(8))
        self.corpo = tk.Frame(direita, bg=c["superficie"], padx=px(28), pady=px(24))
        self.corpo.pack(fill="both", expand=True)
        janela.protocol("WM_DELETE_WINDOW", self.fechar)
        self.mostrar(0)

    def desenhar_lateral(self):
        tela, c, px = self.lateral, self.c, self.px
        tela.delete("all")
        for n in range(4):  # a marca: três quadrados verde-água e um brasa
            x, y = px(24 + n % 2 * 17), px(28 + n // 2 * 17)
            tela.create_rectangle(x, y, x + px(13), y + px(13), fill=BRASA if n == 3 else DESTAQUE, outline="")
        tela.create_text(px(22), px(82), text=NOME, anchor="w", fill=c["tinta"], font=(self.fonte, 15, "bold"))
        for n, nome in enumerate(PASSOS):
            y, atual, feito = px(132 + n * 38), n == self.passo, n < self.passo
            if atual:  # item ativo: fundo tingido e régua na borda
                tela.create_rectangle(px(10), y - px(16), px(190), y + px(16), fill=c["veu"], outline="")
                tela.create_rectangle(0, y - px(10), px(3), y + px(10), fill=DESTAQUE, outline="")
            tela.create_oval(px(22), y - px(10), px(42), y + px(10),
                             outline="" if atual or feito else c["borda"],
                             fill=DESTAQUE if atual else c["elevado"] if feito else "")
            tela.create_text(px(32), y, text="✓" if feito else str(n + 1), font=(self.fonte, 8, "bold"),
                             fill=SOBRE_DESTAQUE if atual else c["destaque_texto"] if feito else c["apagada"])
            tela.create_text(px(52), y, text=nome, anchor="w", fill=c["tinta"] if atual else c["fraca"],
                             font=(self.fonte, 10, "bold" if atual else "normal"))
        tela.create_text(px(22), px(445), text=f"Versão {versao()}", anchor="w", fill=c["apagada"],
                         font=("Consolas", 8))

    def rotulo(self, texto, tamanho=10, cor="tinta", negrito=False, antes=0, depois=8):
        r = tk.Label(self.corpo, text=texto, bg=self.c["superficie"], fg=self.c[cor], justify="left", anchor="w",
                     wraplength=self.px(440), font=(self.fonte, tamanho, "bold" if negrito else "normal"))
        r.pack(fill="x", pady=(self.px(antes), self.px(depois)))
        return r

    def mostrar(self, passo):
        self.passo = passo
        self.desenhar_lateral()
        for filho in self.corpo.winfo_children():
            filho.destroy()
        self.voltar.config(state="normal" if passo in (1, 2) else "disabled")
        self.cancelar.config(state="disabled" if passo >= 3 else "normal")
        self.avancar.config(text=("Avançar", "Avançar", "Instalar", "Instalando…", "Concluir")[passo],
                            state="disabled" if passo == 3 or (passo == 1 and not self.aceito.get()) else "normal")
        (self.boas_vindas, self.termos, self.opcoes, self.progresso, self.fim)[passo]()

    def boas_vindas(self):
        self.rotulo(f"Bem-vindo ao {NOME}", 18, negrito=True, depois=12)
        self.rotulo(APP["frase"], depois=14)
        for item in APP.get("itens", []):
            self.rotulo("•  " + item, depois=4)
        self.rotulo("A instalação é feita só para o seu usuário e não pede senha de administrador.", 9, "fraca",
                    antes=18)

    def termos(self):
        self.rotulo("Termos de uso", 15, negrito=True, depois=4)
        self.rotulo("Leia e aceite para continuar.", 9, "fraca", depois=8)
        try:
            texto = (RECURSOS / "termos.txt").read_text(encoding="utf-8-sig")
        except OSError:
            texto = "O programa é fornecido como está, sem garantia."
        self.texto(self.corpo, texto, 12).pack(fill="x")
        if (RECURSOS / "licencas.txt").is_file():
            link = self.rotulo("Ver licenças", 9, "destaque_texto", antes=6, depois=0)
            link.config(cursor="hand2")
            link.bind("<Button-1>", lambda _: self.licencas())
        Interruptor(self, self.corpo, "Li e aceito os termos de uso", self.aceito,
                    lambda: self.avancar.config(state="normal" if self.aceito.get() else "disabled")
                    ).pack(anchor="w", pady=(self.px(10), 0))

    def licencas(self):
        topo = tk.Toplevel(self.janela, bg=self.c["superficie"])
        topo.title("Licenças")
        topo.geometry(f"{self.px(480)}x{self.px(420)}")
        texto = (RECURSOS / "licencas.txt").read_text(encoding="utf-8-sig")
        self.texto(topo, texto, 20).pack(fill="both", expand=True, padx=8, pady=8)
        topo.transient(self.janela)
        topo.grab_set()

    def opcoes(self):
        self.rotulo("Opções de instalação", 15, negrito=True, depois=14)
        self.rotulo("Pasta de instalação", 9, "fraca", depois=2)
        self.rotulo(str(DESTINO), 9, depois=18)
        for texto, variavel in (("Criar atalho na área de trabalho", self.area),
                                ("Iniciar junto com o Windows", self.iniciar)):
            Interruptor(self, self.corpo, texto, variavel).pack(anchor="w", pady=self.px(4))
        self.rotulo("O atalho no menu Iniciar é sempre criado. Ajustes e arquivos de uma instalação anterior "
                    "são mantidos.", 9, "fraca", antes=18)

    def progresso(self):
        self.rotulo("Instalando", 15, negrito=True, depois=14)
        self.situacao = self.rotulo("Copiando arquivos…", depois=10)
        self.barra = ttk.Progressbar(self.corpo, maximum=100)
        self.barra.pack(fill="x")

    def fim(self):
        self.rotulo("Instalação concluída", 18, negrito=True, depois=12)
        self.rotulo(f"O {NOME} está pronto para usar.", depois=12)
        self.rotulo(APP.get("depois", ""), 9, "fraca", depois=18)
        Interruptor(self, self.corpo, f"Abrir o {NOME} agora", self.abrir).pack(anchor="w")

    def seguir(self):
        if self.passo == 2:
            return self.comecar()
        if self.passo == 4:
            if self.abrir.get() and self.exe and not TESTE:
                abrir_programa(self.exe, False)
            return self.janela.destroy()
        self.mostrar(self.passo + 1)

    def comecar(self):
        if aberto():
            return messagebox.showwarning(NOME, f"Feche o {NOME} (ícone perto do relógio, Sair) e tente de novo.")
        self.mostrar(3)
        self.instalando = True
        area, com_windows = self.area.get(), self.iniciar.get()

        def trabalho(avanco):
            exe = instalar(avanco)
            criar_atalhos(exe, area, com_windows)
            (DESTINO / "aceite.txt").write_text(f"Termos de uso aceitos em {datetime.now():%d/%m/%Y %H:%M}\n",
                                                encoding="utf-8")
            return exe

        def andamento(valor):
            self.barra["value"] = valor
            if valor >= 100:
                self.situacao.config(text="Criando atalhos…")

        def fim(exe, erro):
            self.instalando = False
            if erro:
                messagebox.showerror(NOME, f"Não consegui instalar:\n{erro}")
                return self.mostrar(2)
            self.exe = exe
            self.mostrar(4)

        em_segundo_plano(self.janela, trabalho, andamento, fim)

    def fechar(self):
        if self.instalando:
            return
        if self.passo == 4 or messagebox.askyesno(NOME, "Cancelar a instalação?"):
            self.janela.destroy()


class Atualizacao(Janela):
    """Sem perguntas: espera o programa fechar, troca os arquivos e abre de novo."""

    def __init__(self, bandeja):
        super().__init__(f"Atualização do {NOME}", 420, 120)
        c, px = self.c, self.px
        self.bandeja, self.falhou = bandeja, False
        self.janela.protocol("WM_DELETE_WINDOW", lambda: None)
        tk.Label(self.janela, text=f"Atualizando para a versão {versao()}…", bg=c["superficie"], fg=c["tinta"],
                 font=(self.fonte, 10)).pack(padx=px(20), pady=(px(26), px(14)), anchor="w")
        self.barra = ttk.Progressbar(self.janela, maximum=100, length=px(380))
        self.barra.pack()

    def comecar(self):
        def trabalho(avanco):
            limite = time.time() + 40
            while aberto():
                if time.time() > limite:
                    raise OSError(f"feche o {NOME} (ícone perto do relógio, Sair) e tente de novo")
                time.sleep(0.5)
            return instalar(avanco)

        def fim(_, erro):
            if erro:
                self.falhou = True
                if not TESTE:
                    messagebox.showerror(NOME, f"Não consegui atualizar:\n{erro}")
            exe = DESTINO / EXE
            if not TESTE and exe.is_file() and not aberto():
                abrir_programa(exe, self.bandeja)
            self.janela.destroy()

        em_segundo_plano(self.janela, trabalho, lambda v: self.barra.configure(value=v), fim)


def main():
    if not unico():
        if "--atualizar" not in sys.argv and "--silencioso" not in sys.argv:
            ctypes.windll.user32.MessageBoxW(None, f"Já há uma instalação do {NOME} em andamento.", NOME, 0x40)
        return  # quem chegou primeiro faz o serviço
    if "--silencioso" in sys.argv:
        instalar(lambda _: None)
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # texto nítido em telas com escala
    except (AttributeError, OSError):
        pass
    if "--atualizar" in sys.argv:
        janela = Atualizacao("--bandeja" in sys.argv)
        janela.janela.after(50, janela.comecar)
        janela.janela.mainloop()
        sys.exit(1 if janela.falhou else 0)
    Assistente().janela.mainloop()


if __name__ == "__main__":
    main()
