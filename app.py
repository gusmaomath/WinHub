"""WinHub: ícone perto do relógio, janela de ajustes e os módulos."""
import ctypes
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import desktop

desktop.preparar_dpi()

import pystray
import webview
from PIL import Image, ImageDraw

import atalho
import atualizacao
import biblioteca
import config
import lancador
import midia
import papel
import sistema
import widgets

RECURSOS = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))


class Api:
    """Funções que só a janela de ajustes enxerga."""

    def __init__(self, cfg, modulo, busca=None):
        self._cfg, self._papel, self._lancador = cfg, modulo, busca
        self._janela = None
        self._atualizar = None
        self._widgets = None

    def widget(self, nome, ligado):
        if nome not in widgets.TIPOS:
            raise ValueError("widget desconhecido")
        self._cfg.dados["widgets"][nome]["ligado"] = bool(ligado)
        self._cfg.salvar()
        if self._widgets:
            self._widgets.aplicar()
        return self.estado()

    def travar_widgets(self, travado):
        self._cfg.dados["travar_widgets"] = bool(travado)
        self._cfg.salvar()
        return self.estado()

    def estado(self):
        itens, cenas = biblioteca.listar()
        escolhas = self._cfg.dados["papel"]
        telas = [{**m, "arquivo": Path(escolhas[m["id"]]).name if escolhas.get(m["id"]) else ""}
                 for m in desktop.monitores()]
        return {"telas": telas, "pausar": self._cfg.dados["pausar"], "biblioteca": itens, "cenas": cenas,
                "atalho": self._cfg.dados["atalho"], "atalhos": {k: v[2] for k, v in atalho.OPCOES.items()},
                "atalho_erro": self._lancador.atalho.erro if self._lancador else "",
                "versao": atualizacao.versao()[0], "autoatualizar": self._cfg.dados["autoatualizar"],
                "inicia": sistema.inicia_com_windows(), "travar_widgets": self._cfg.dados["travar_widgets"],
                "widgets": [{"nome": n, "titulo": t[0], "ligado": self._cfg.dados["widgets"][n]["ligado"]}
                            for n, t in widgets.TIPOS.items()]}

    def definir(self, monitor, arquivo):
        if arquivo and not papel.tipo_de(arquivo):
            raise ValueError("formato não aceito")
        if arquivo:
            self._cfg.dados["papel"][monitor] = arquivo
        else:
            self._cfg.dados["papel"].pop(monitor, None)
        self._cfg.salvar()
        self._papel.aplicar()
        return self.estado()

    def escolher(self, monitor):
        extensoes = ";".join("*" + e for e in sorted(papel.VIDEOS | papel.IMAGENS | papel.PAGINAS))
        escolha = self._janela.create_file_dialog(webview.FileDialog.OPEN,
                                                  file_types=(f"Papel de parede ({extensoes})",))
        return self.definir(monitor, escolha[0]) if escolha else self.estado()

    def trocar_atalho(self, nome):
        if nome not in atalho.OPCOES:
            raise ValueError("atalho desconhecido")
        self._cfg.dados["atalho"] = nome
        self._cfg.salvar()
        if self._lancador:
            self._lancador.trocar_atalho(nome)
        return self.estado()

    def pausar(self, ligado):
        self._cfg.dados["pausar"] = bool(ligado)
        self._cfg.salvar()
        return self.estado()

    def autoatualizar(self, ligado):
        self._cfg.dados["autoatualizar"] = bool(ligado)
        self._cfg.salvar()
        return self.estado()

    def iniciar_com_windows(self, ligado):
        sistema.definir_inicio(bool(ligado))
        return self.estado()

    def procurar_atualizacao(self):
        """Botão da tela: instala já, se houver versão nova."""
        s = atualizacao.situacao(agora=True)
        if not s["consultou"]:
            raise ValueError("não consegui falar com o GitHub")
        if not s["nova"]:
            return "Você já está na versão mais nova."
        if not sistema.INSTALADO:
            return f"Há a versão {s['nova']}."
        self._atualizar(atualizacao.baixar())
        return f"Instalando a versão {s['nova']}…"


def figura():
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for x, y in ((6, 6), (35, 6), (6, 35), (35, 35)):
        d.rounded_rectangle([x, y, x + 23, y + 23], radius=6, fill=(110, 139, 255, 255))
    return img


def vigiar(cfg, saindo, visivel, atualizar, icone):
    """Procura versão nova ao abrir e de hora em hora; instala sozinho se estiver ligado."""
    tentativa = config.DADOS / "atualizacao.txt"
    proxima, nova, avisada, abrindo, espera = 0.0, "", "", True, 5
    while not saindo.wait(espera):
        espera = 15
        try:
            if time.time() >= proxima:
                proxima = time.time() + 3600
                nova = atualizacao.situacao()["nova"]
            if nova:
                # cada versão é tentada uma vez: se a instalação falhar, não fica em repetição
                ja_tentou = tentativa.is_file() and tentativa.read_text(encoding="utf-8") == nova
                if cfg.dados["autoatualizar"] and sistema.INSTALADO and not ja_tentou:
                    if abrindo or not visivel.is_set():  # não fecha a tela no meio de um ajuste
                        tentativa.write_text(nova, encoding="utf-8")
                        atualizar(atualizacao.baixar())
                        return
                elif nova != avisada:
                    icone.notify(f"Versão {nova} disponível.", "WinHub")
                    avisada = nova
            abrindo = False
        except Exception as erro:  # a atualização nunca derruba o programa
            abrindo = False
            print(f"atualização: {erro}", flush=True)


def main():
    if "--remover" in sys.argv:
        return sistema.remover()
    if getattr(sys, "frozen", False):  # sem console: os registros vão para um arquivo
        config.DADOS.mkdir(exist_ok=True)
        sys.stdout = sys.stderr = open(config.DADOS / "winhub.log", "w", encoding="utf-8", buffering=1)
    try:
        midia.iniciar()
    except OSError:
        ctypes.windll.user32.MessageBoxW(None, "O WinHub já está aberto (veja o ícone perto do relógio).",
                                         "WinHub", 0x40)
        return
    cfg = config.Config()
    modulo = papel.Papel(cfg)
    api = Api(cfg, modulo)
    escondida = "--bandeja" in sys.argv
    janela = webview.create_window("WinHub", str(RECURSOS / "ajustes.html"), js_api=api, width=1000, height=700,
                                   hidden=escondida, background_color="#0f1115")
    api._janela = janela
    try:  # criado depois: a janela de ajustes continua sendo a principal
        lanc = lancador.Lancador(cfg)
    except Exception as erro:  # um módulo com defeito não impede os outros
        print(f"lançador: {erro}", flush=True)
        lanc = None
    api._lancador = lanc
    cartoes = api._widgets = widgets.Widgets(cfg)
    saindo = threading.Event()
    visivel = threading.Event()
    if not escondida:
        visivel.set()

    def ao_fechar():
        if saindo.is_set():
            return True
        visivel.clear()
        janela.hide()  # o papel de parede continua
        return False

    def abrir(*_):
        visivel.set()
        janela.show()
        janela.restore()

    def sair(*_):
        saindo.set()
        modulo.parar()
        cartoes.parar()
        if lanc:
            lanc.parar()
        icone.stop()
        janela.destroy()

    def atualizar(instalador):
        # sem isto o instalador herdaria a pasta temporária deste programa
        os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        subprocess.Popen([str(instalador), "--atualizar"] + ([] if visivel.is_set() else ["--bandeja"]))
        sair()  # o instalador precisa do programa fechado

    api._atualizar = atualizar
    janela.events.closing += ao_fechar
    icone = pystray.Icon("winhub", figura(), "WinHub", pystray.Menu(
        pystray.MenuItem("Abrir", abrir, default=True), pystray.MenuItem("Sair", sair)))
    icone.run_detached()
    threading.Thread(target=vigiar, args=(cfg, saindo, visivel, atualizar, icone), daemon=True).start()

    def ligar():
        for nome, parte in (("papel", modulo), ("lançador", lanc), ("widgets", cartoes)):
            try:
                if parte:
                    parte.iniciar()
            except Exception as erro:  # o programa abre mesmo se um módulo falhar
                print(f"{nome}: {erro}", flush=True)

    webview.start(ligar, private_mode=False, storage_path=str(config.DADOS / "janela"))
    icone.stop()


if __name__ == "__main__":
    main()
