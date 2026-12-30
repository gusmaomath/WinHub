"""WinHub: ícone perto do relógio, janela do programa e os módulos."""
import ctypes
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

from area import desktop

desktop.preparar_dpi()

import pystray
import webview
from PIL import Image, ImageDraw
from webview.dom import DOMEventHandler

from nucleo import atualizacao
from area import barra
from nucleo import config
from nucleo import idioma
from nucleo import instancia
from nucleo.idioma import tr
from pesquisa import lancador
from nucleo import midia
from area import papel
from nucleo import sistema
from nucleo import tema
from area import widgets
from api import Api
from nucleo.caminhos import INTERFACE



def porta_livre():
    """O pywebview usaria sempre a 42001, que outro programa pode estar ocupando."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def figura():
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for x, y in ((6, 6), (35, 6), (6, 35), (35, 35)):
        cor = (255, 91, 53, 255) if (x, y) == (35, 35) else (0, 167, 153, 255)
        d.rounded_rectangle([x, y, x + 23, y + 23], radius=6, fill=cor)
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
                        if atualizacao.instalar(atualizar):
                            return
                elif nova != avisada:
                    icone.notify(tr(f"Versão {nova} disponível."), "WinHub")
                    avisada = nova
            abrindo = False
        except Exception as erro:  # a atualização nunca derruba o programa
            abrindo = False
            print(f"atualização: {erro}", flush=True)


def aceitar_arrastados(janela, api):
    """Arquivos soltos na janela entram na biblioteca (só o pywebview sabe o caminho completo)."""
    def soltar(evento):
        caminhos = [a.get("pywebviewFullPath") for a in evento.get("dataTransfer", {}).get("files", [])]
        caminhos = [c for c in caminhos if c]
        if caminhos:
            r = api._importar(caminhos)
            janela.evaluate_js(f"window.importados && importados({len(r['novos'])}, {len(r['recusados'])})")

    janela.dom.document.events.dragover += DOMEventHandler(lambda _: None, True, False, debounce=200)
    janela.dom.document.events.drop += DOMEventHandler(soltar, True, False)


def main():
    if "--remover" in sys.argv:
        return sistema.remover()
    if getattr(sys, "frozen", False):  # sem console: os registros vão para um arquivo
        config.DADOS.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(config.DADOS / "winhub.log", "w", encoding="utf-8", buffering=1)
    try:
        midia.iniciar()
    except OSError:  # já há um aberto: ele é chamado para a frente
        if "--bandeja" in sys.argv or instancia.chamar():
            return
        ctypes.windll.user32.MessageBoxW(None, tr("O WinHub já está aberto (veja o ícone perto do relógio)."),
                                         "WinHub", 0x40)
        return
    cfg = config.Config(desktop.monitores())
    idioma.definir(cfg.dados.get("idioma"))
    modulo = papel.Papel(cfg)
    cartao = widgets.Widgets(cfg)
    faixa = barra.Barra(cfg)
    api = Api(cfg, modulo, cartao, modulo_barra=faixa)
    escondida = "--bandeja" in sys.argv
    janela = webview.create_window("WinHub", str(INTERFACE / "app.html"), js_api=api, width=1320, height=840,
                                   min_size=(980, 640), maximized=True, hidden=escondida, background_color=tema.FUNDO[tema.escuro(cfg.dados["tema"])])
    api._janela = janela
    try:  # criado depois: a janela do programa continua sendo a principal
        lanc = lancador.Lancador(cfg)
    except Exception as erro:  # um módulo com defeito não impede os outros
        print(f"lançador: {erro}", flush=True)
        lanc = None
    api._lancador = lanc
    saindo = threading.Event()
    visivel = threading.Event()
    if not escondida:
        visivel.set()

    def na_janela(codigo):
        # fora da linha da interface, para não travar o fechamento
        threading.Thread(target=janela.evaluate_js, args=(codigo,), daemon=True).start()

    def ao_fechar():
        if saindo.is_set():
            return True
        visivel.clear()
        janela.hide()  # o papel de parede continua
        na_janela("window.dormir && dormir()")
        return False

    def abrir(*_):
        visivel.set()
        janela.show()
        janela.maximize()  # abre sempre ocupando a tela, mesmo que tenha sido reduzida
        instancia.para_frente(janela)
        na_janela("window.acordar && acordar()")

    def sair(*_):
        saindo.set()
        modulo.parar()
        cartao.parar()
        faixa.parar()  # a barra volta a ser como era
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

    def trocar_idioma():
        """Recarrega as janelas abertas para o texto novo aparecer sem reiniciar."""
        icone.update_menu()
        abertas = [j for j in webview.windows]
        threading.Timer(0.3, lambda: [j.evaluate_js("location.reload()") for j in abertas]).start()

    api._trocar_idioma = trocar_idioma
    janela.events.closing += ao_fechar
    janela.events.shown += lambda: tema.barra_de_titulo(janela, cfg.dados["tema"])
    janela.events.loaded += lambda: tema.barra_de_titulo(janela, cfg.dados["tema"])
    # o maximized=True de cima não basta: a biblioteca redimensiona a janela depois
    janela.events.shown += lambda: visivel.is_set() and janela.maximize()
    janela.events.loaded += lambda: aceitar_arrastados(janela, api)
    janela.events.loaded += lambda: visivel.is_set() or na_janela("window.dormir && dormir()")
    icone = pystray.Icon("winhub", figura(), "WinHub", pystray.Menu(
        pystray.MenuItem(lambda _: tr("Abrir"), abrir, default=True), pystray.MenuItem(lambda _: tr("Sair"), sair)))
    icone.run_detached()
    instancia.atender(abrir)
    threading.Thread(target=vigiar, args=(cfg, saindo, visivel, atualizar, icone), daemon=True).start()

    def ligar():
        for nome, parte in (("papel", modulo), ("lançador", lanc), ("mídia", cartao), ("barra", faixa)):
            try:
                if parte:
                    parte.iniciar()
            except Exception as erro:  # o programa abre mesmo se um módulo falhar
                print(f"{nome}: {erro}", flush=True)

    webview.start(ligar, private_mode=False, http_port=porta_livre(), storage_path=str(config.DADOS / "janela"))
    icone.stop()


if __name__ == "__main__":
    main()
