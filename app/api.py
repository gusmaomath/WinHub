"""Funções que só a janela do programa enxerga."""
import re
import shutil
from pathlib import Path

import webview

from pesquisa import atalho
from nucleo import atualizacao
from area import barra
from area import biblioteca
from nucleo import config
from informacoes import dados_vivos
from area import desktop
from informacoes import mercado
from nucleo import midia
from area import papel
from nucleo import sistema
import time
from nucleo import tema
from area import weengine
from area import widgets

TIPOS = ("relogio", "sistema", "clima", "texto", "imagem", "mercado")
ITENS_DO_SISTEMA = ("cpu", "memoria", "gpu", "gpu_temp", "vram", "disco", "rede", "ligado", "bateria", "lixeira")
FORMATOS = {"dia": ("longo", "curto", "simples"), "data": ("ponto", "extenso", "longa", "media", "numerica", "curta"),
            "hora": ("24", "24s", "12", "12s")}


def _numero(valor, minimo, maximo, padrao):
    try:
        return min(maximo, max(minimo, float(valor)))
    except (TypeError, ValueError):
        return padrao


def _escolha(valor, opcoes):
    return valor if valor in opcoes else opcoes[0]


def _cor(valor, padrao="#ffffff"):
    return valor if isinstance(valor, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", valor) else padrao


def limpar_parte(p):
    """Uma linha do relógio: dia da semana, data ou hora."""
    tipo = p.get("tipo")
    if tipo not in FORMATOS:
        raise ValueError("parte de relógio desconhecida")
    return {"tipo": tipo, "ligado": bool(p.get("ligado", True)), "formato": _escolha(p.get("formato"), FORMATOS[tipo]),
            "fonte": str(p.get("fonte") or "")[:120], "cor": _cor(p.get("cor"), ""),
            "tamanho": _numero(p.get("tamanho"), 0.1, 5, 1), "espaco": _numero(p.get("espaco"), -0.2, 1.5, 0),
            "peso": int(_numero(p.get("peso"), 100, 900, 400)), "caixa": _escolha(p.get("caixa"), ("normal", "alta", "baixa")),
            "antes": str(p.get("antes") or "")[:20], "depois": str(p.get("depois") or "")[:20],
            "acentos": bool(p.get("acentos", True))}


EFEITOS = ("chuva", "neve", "poeira", "vagalumes", "neblina", "luz", "vinheta")


def limpar_efeito(e):
    if e.get("tipo") not in EFEITOS:
        raise ValueError("efeito desconhecido")
    return {"id": str(e.get("id") or config.novo_id())[:20], "tipo": e["tipo"], "ligado": bool(e.get("ligado", True)),
            "frente": bool(e.get("frente")), "cor": _cor(e.get("cor")), "opacidade": _numero(e.get("opacidade"), 0, 100, 60),
            "quantidade": _numero(e.get("quantidade"), 1, 100, 50), "velocidade": _numero(e.get("velocidade"), 10, 300, 100),
            "tamanho": _numero(e.get("tamanho"), 20, 300, 100), "angulo": _numero(e.get("angulo"), -45, 45, 10)}


MOLDURAS = ("nenhum", "vidro", "cristal", "fosco", "escuro", "claro", "solido", "gradiente", "contorno", "neon", "linha")
ESTILOS_DO_SISTEMA = ("linhas", "numero", "anel", "arco", "segmentos", "historico", "colunas", "texto")
ESTILOS_DO_MERCADO = ("lista", "cartoes", "chips", "destaque", "colunas", "letreiro", "texto")


def limpar_elemento(e):
    """Só guarda o que o programa conhece, com valores dentro dos limites."""
    if e.get("tipo") not in TIPOS:
        raise ValueError("elemento desconhecido")
    limpo = {"id": str(e.get("id") or config.novo_id())[:20], "tipo": e["tipo"],
             "x": _numero(e.get("x"), 0, 100, 50), "y": _numero(e.get("y"), 0, 100, 50),
             "tamanho": _numero(e.get("tamanho"), 0.8, 90, 4), "opacidade": _numero(e.get("opacidade"), 0.05, 1, 1),
             "fonte": str(e.get("fonte") or "Segoe UI")[:120], "cor": str(e.get("cor") or "#ffffff")[:9]}
    for chave in ("cartao", "sombra", "segundos", "data", "formato12", "cores_variacao"):
        if chave in e:
            limpo[chave] = bool(e[chave])
    if "texto" in e:
        limpo["texto"] = str(e["texto"])[:500]
    for chave, minimo, maximo, padrao in (("espaco", -0.2, 1.5, 0), ("palavras", 0, 2, 0), ("linha", 0.7, 2.5, 1.15),
                                          ("peso", 100, 900, 400), ("contorno", 0, 10, 0), ("brilho", 0, 100, 0),
                                          ("rotacao", -180, 180, 0)):
        if chave in e:
            limpo[chave] = _numero(e[chave], minimo, maximo, padrao)
    for chave in ("italico", "maiusculas"):
        if chave in e:
            limpo[chave] = bool(e[chave])
    for chave in ("contorno_cor", "brilho_cor", "destaque", "cor_rotulo"):
        if chave in e:
            limpo[chave] = _cor(e[chave])
    if isinstance(e.get("moldura"), dict):
        m = e["moldura"]
        limpo["moldura"] = {
            "tipo": _escolha(m.get("tipo"), MOLDURAS), "cor": _cor(m.get("cor")), "cor2": _cor(m.get("cor2")),
            **{chave: _numero(m.get(chave), 0, maximo, padrao) for chave, maximo, padrao in
               (("forca", 100, 10), ("raio", 100, 26), ("folga", 100, 50), ("borda", 100, 60), ("sombra", 100, 45),
                ("desfoque", 40, 6), ("refracao", 100, 45))}}
    if isinstance(e.get("vidro"), dict):
        v = e["vidro"]
        limpo["vidro"] = {"desfoque": _numero(v.get("desfoque"), 0, 30, 3), "refracao": _numero(v.get("refracao"), 0, 100, 45),
                          "tinta": _numero(v.get("tinta"), 0, 80, 10), "cor": _cor(v.get("cor")),
                          "brilho": _numero(v.get("brilho"), 0, 100, 55), "raio": _numero(v.get("raio"), 0, 100, 40)}
    if e["tipo"] == "relogio":
        limpo["idioma"] = _escolha(e.get("idioma"), ("pt-BR", "en-US", "es-ES", "fr-FR"))
        limpo["alinhar"] = _escolha(e.get("alinhar"), ("centro", "esquerda", "direita"))
        limpo["entre"] = _numero(e.get("entre"), 0, 3, 0.1)
        if isinstance(e.get("partes"), list):
            limpo["partes"] = [limpar_parte(p) for p in e["partes"][:6]]
    elif e["tipo"] == "sistema":
        if isinstance(e.get("itens"), list):
            limpo["itens"] = [i for i in dict.fromkeys(e["itens"]) if i in ITENS_DO_SISTEMA]
        limpo["estilo"] = _escolha("linhas" if e.get("estilo") == "barra" else e.get("estilo"), ESTILOS_DO_SISTEMA)
    elif e["tipo"] == "mercado":
        codigos = [mercado.valido(c) for c in e.get("ativos", [])[:12]]
        limpo["ativos"] = [c for c in dict.fromkeys(codigos) if c]
        limpo["estilo"] = _escolha(e.get("estilo"), ESTILOS_DO_MERCADO)
    elif e["tipo"] == "imagem":
        arquivo = Path(str(e.get("arquivo", "")))
        if arquivo.parent != biblioteca.pasta("biblioteca"):
            raise ValueError("imagem fora da biblioteca")
        limpo["arquivo"] = str(arquivo)
    return limpo


def limpar_barra(a):
    def estado(e):
        return {"opacidade": int(_numero(e.get("opacidade"), 5, 100, 100)), "cor": _cor(e.get("cor"), "#000000"),
                "forca": int(_numero(e.get("forca"), 0, 100, 0)), "raio": int(_numero(e.get("raio"), 0, 40, 0)),
                "margem_x": int(_numero(e.get("margem_x"), 0, 600, 0)), "margem_y": int(_numero(e.get("margem_y"), 0, 12, 0))}
    passar = int(_numero(a.get("passar"), 0, 100, 0))
    return {"ligado": bool(a.get("ligado")), "transparente": bool(a.get("transparente")), "passar": passar and max(5, passar),
            "area": estado(a.get("area") or {}), "janela": estado(a.get("janela") or {})}


TEMAS_DA_BUSCA = ("vidro", "cristal", "fosco", "escuro", "claro", "solido", "gradiente", "contorno", "neon", "linha",
                  "nenhum")


def limpar_busca(b):
    p = config.BUSCA
    return {"tema": _escolha(b.get("tema"), TEMAS_DA_BUSCA), "cor": _cor(b.get("cor"), p["cor"]),
            "opacidade": int(_numero(b.get("opacidade"), 0, 100, p["opacidade"])),
            "texto_cor": _cor(b.get("texto_cor")), "transparente": bool(b.get("transparente")),
            "cor2": _cor(b.get("cor2"), p["cor2"]), "destaque": _cor(b.get("destaque"), p["destaque"]),
            "raio": int(_numero(b.get("raio"), 0, 40, p["raio"])), "desfoque": int(_numero(b.get("desfoque"), 0, 40, p["desfoque"])),
            "refracao": int(_numero(b.get("refracao"), 0, 100, p["refracao"])),
            "fonte": str(b.get("fonte") or "Segoe UI")[:120], "letra": int(_numero(b.get("letra"), 14, 32, p["letra"])),
            "largura": int(_numero(b.get("largura"), 420, 1100, p["largura"])),
            "resultados": int(_numero(b.get("resultados"), 3, 10, p["resultados"])),
            "posicao": _escolha(b.get("posicao"), ("alto", "centro", "baixo")),
            "icones": bool(b.get("icones", True)), "dica": str(b.get("dica") or "")[:60]}

class Api:
    def __init__(self, cfg, modulo_papel, cartao, lancador=None, modulo_barra=None):
        self._cfg, self._papel, self._cartao, self._lancador = cfg, modulo_papel, cartao, lancador
        self._barra = modulo_barra
        self._janela = None
        self._atualizar = None
        self._fontes = None

    # ---------- leitura ----------

    def _item(self, item):
        animado = item["tipo"] in ("animado", "aovivo")
        existe = animado or Path(item["arquivo"]).is_file()
        url = item["arquivo"] if animado else midia.publicar(item["id"], item["arquivo"]) if existe else ""
        return {"id": item["id"], "nome": item["nome"], "tipo": item["tipo"], "existe": existe, "url": url,
                "incluido": item["id"].startswith("inc_"),
                "ajustes": item["ajustes"], "camadas": [self._papel.elemento(e) for e in item["camadas"]]}

    def tema_janela(self):
        """Chamado quando o Windows troca de modo com o programa aberto."""
        tema.barra_de_titulo(self._janela, self._cfg.dados["tema"])

    def estado(self):
        cfg = self._cfg.dados
        telas_windows = desktop.monitores()
        telas = {}
        for m in telas_windows:
            t = self._cfg.tela(m["id"])
            telas[m["id"]] = {**t, "elementos": [self._papel.elemento(e) for e in t["elementos"]]}
            m["escala"] = widgets.escala(m)
        if self._fontes is None:
            try:
                self._fontes = biblioteca.fontes_do_windows()
            except Exception as erro:
                print(f"fontes: {erro}", flush=True)
                self._fontes = ["Segoe UI", "Arial"]
        we_previas = {}
        try:
            papeis = {t["numero"]: t for t in weengine.telas(len(telas_windows))}
            for m in telas_windows:
                t = papeis.get(weengine.indice(telas_windows, m["id"]))
                if t and t["previa"]:
                    we_previas[m["id"]] = midia.publicar(f"wp{t['numero']}", t["previa"])
        except (OSError, ValueError, KeyError) as erro:
            print(f"wallpaper engine: {erro}", flush=True)
        return {"monitores": telas_windows, "telas": telas, "we_previas": we_previas,
                "biblioteca": [self._item(i) for i in cfg["biblioteca"] + config.INCLUIDOS],
                "busca": {**config.BUSCA, **cfg["busca"]}, "busca_estilos": config.ESTILOS_BUSCA, "mercado_opcoes": mercado.opcoes(),
                "busca_url": f"{midia.BASE}/busca/lancador.html?previa=1",
                "fontes_incluidas": biblioteca.fontes_incluidas(),
                "fundo_windows": {m["id"]: papel.fundo_windows(m["id"]) for m in telas_windows},
                "cena_url": f"{midia.BASE}/cena/cena.html?editar=1", "fontes_url": f"{midia.BASE}/fontes/",
                "fontes": self._fontes, "fontes_importadas": biblioteca.fontes_importadas(),
                "midia": cfg["midia"], "cidade": cfg["cidade"], "pausar": cfg["pausar"],
                "travar_widgets": cfg["travar_widgets"], "autoatualizar": cfg["autoatualizar"],
                "tema": cfg["tema"], "ignorar_tela_cheia": cfg["ignorar_tela_cheia"],
                "atalho": cfg["atalho"], "atalhos": {k: v[2] for k, v in atalho.OPCOES.items()},
                "atalho_erro": self._lancador.atalho.erro if self._lancador else "",
                "inicia": sistema.inicia_com_windows(), "versao": atualizacao.versao()[0]}

    def _aplicar(self):
        self._cfg.salvar()
        self._papel.aplicar()

    # ---------- telas ----------

    def salvar_tela(self, monitor, tela):
        atual = self._cfg.tela(str(monitor))
        fundo = tela.get("fundo")
        atual.update(fundo=fundo if self._cfg.item(fundo) else None,
                     encaixe=tela.get("encaixe") if tela.get("encaixe") in ("cover", "contain", "fill") else "cover",
                     zoom=_numero(tela.get("zoom"), 1, 4, 1), px=_numero(tela.get("px"), 0, 100, 50),
                     py=_numero(tela.get("py"), 0, 100, 50),
                     elementos=[limpar_elemento(e) for e in tela.get("elementos", [])[:40]],
                     efeitos=[limpar_efeito(e) for e in tela.get("efeitos", [])[:8]])
        self._aplicar()
        return True

    def posicionar_midia(self, monitor, x, y):
        """Recebe o centro do cartão em % do monitor e guarda em pixels."""
        m = next((t for t in desktop.monitores() if t["id"] == monitor), None)
        if not m:
            raise ValueError("monitor desconhecido")
        e = widgets.escala(m)
        self._cfg.dados["midia"].update(
            monitor=m["id"], x=round(_numero(x, 0, 100, 50) / 100 * m["largura"] - widgets.LARGURA * e / 2),
            y=round(_numero(y, 0, 100, 50) / 100 * m["altura"] - widgets.ALTURA * e / 2))
        self._cfg.salvar()
        self._cartao.aplicar()
        return self.estado()

    def ligar_midia(self, ligado, monitor=None):
        self._cfg.dados["midia"]["ligado"] = bool(ligado)
        if monitor and monitor != self._cfg.dados["midia"]["monitor"]:
            self._cfg.dados["midia"].update(monitor=monitor, x=None, y=None)
        self._cfg.salvar()
        self._cartao.aplicar()
        return self.estado()

    # ---------- biblioteca ----------

    def _importar(self, caminhos):
        novos, recusados = biblioteca.importar(self._cfg, caminhos)
        return {"estado": self.estado(), "novos": [i["id"] for i in novos], "recusados": recusados}

    def _escolher_arquivos(self, rotulo, extensoes, varios=True):
        filtro = f"{rotulo} ({';'.join('*' + e for e in sorted(extensoes))})"
        return self._janela.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=varios,
                                               file_types=(filtro,)) or []

    def importar(self):
        return self._importar(self._escolher_arquivos("Vídeos GIFs e imagens", biblioteca.VIDEOS | biblioteca.IMAGENS))

    def importar_fonte(self):
        return self._importar(self._escolher_arquivos("Fontes", biblioteca.FONTES))

    def escolher_imagem(self):
        """Copia uma imagem para usar como camada ou widget."""
        escolha = self._escolher_arquivos("Imagens e GIFs", biblioteca.IMAGENS, varios=False)
        if not escolha:
            return None
        origem = Path(escolha[0])
        if origem.suffix.lower() not in biblioteca.IMAGENS:
            raise ValueError("escolha uma imagem")
        ident = config.novo_id()
        destino = biblioteca.pasta("biblioteca") / (ident + origem.suffix.lower())
        shutil.copyfile(origem, destino)
        return {"id": ident, "arquivo": str(destino), "url": midia.publicar("c" + ident, destino)}

    def excluir(self, ident):
        if str(ident).startswith("inc_"):
            raise ValueError("os fundos que vêm com o programa não podem ser excluídos")
        biblioteca.excluir(self._cfg, str(ident))
        self._papel.aplicar()
        return self.estado()

    def salvar_item(self, ident, nome, ajustes, camadas):
        item = self._cfg.item(ident)
        if not item or str(ident).startswith("inc_"):
            raise ValueError("duplique o fundo para editar")
        limites = {"brilho": (20, 180, 100), "contraste": (50, 150, 100), "saturacao": (0, 200, 100),
                   "desfoque": (0, 40, 0), "tomForca": (0, 80, 0), "velocidade": (25, 200, 100)}
        limpos = {k: _numero(ajustes.get(k), a, b, p) for k, (a, b, p) in limites.items() if k in ajustes}
        if ajustes.get("tom"):
            limpos["tom"] = str(ajustes["tom"])[:9]
        ids = [limpar_elemento(e) for e in camadas[:20] if e.get("tipo") in ("texto", "imagem")]
        item.update(nome=str(nome)[:80] or item["nome"], ajustes=limpos, camadas=ids)
        self._aplicar()
        return self.estado()

    def duplicar(self, ident):
        item = self._cfg.item(ident)
        if not item:
            raise ValueError("item não encontrado")
        copia = {**item, "id": config.novo_id(), "nome": item["nome"] + " (cópia)",
                 "ajustes": dict(item["ajustes"]), "camadas": [dict(c) for c in item["camadas"]]}
        self._cfg.dados["biblioteca"].append(copia)
        self._cfg.salvar()
        return {"estado": self.estado(), "id": copia["id"]}

    def wallpaper_engine(self):
        itens, cenas = biblioteca.do_wallpaper_engine()
        for n, i in enumerate(itens):
            i["previa_url"] = midia.publicar(f"we{n}", i["previa"]) if i["previa"] else ""
        return {"itens": itens, "cenas": cenas}

    def adicionar_do_wallpaper_engine(self, arquivo):
        item = next((i for i in biblioteca.do_wallpaper_engine()[0] if i["arquivo"] == arquivo), None)
        if not item:
            raise ValueError("item não encontrado")
        existente = next((i for i in self._cfg.dados["biblioteca"] if i["arquivo"] == arquivo), None)
        if not existente:
            self._cfg.dados["biblioteca"].append({"id": config.novo_id(), "nome": item["nome"], "tipo": item["tipo"],
                                                  "arquivo": arquivo, "ajustes": {}, "camadas": []})
            self._cfg.salvar()
        return self.estado()

    # ---------- barra de tarefas, busca e fontes ----------

    def barra_estado(self):
        return {"ajustes": self._cfg.dados["barra"], "windows": barra.comportamento(),
                "aviso": self._barra.aviso if self._barra else ""}

    def barra_salvar(self, ajustes):
        self._cfg.dados["barra"] = limpar_barra(ajustes)
        self._cfg.salvar()
        if self._barra:
            self._barra.aplicar()
        return self.barra_estado()

    def barra_opcao(self, nome, valor):
        barra.definir(str(nome), valor)
        return self.barra_estado()

    # ---------- camadas do Wallpaper Engine ----------

    def we_estado(self):
        monitores = desktop.monitores()
        feitas = self._cfg.dados.get("we", {})
        saida = []
        for t in weengine.telas(len(monitores)):
            # o Wallpaper Engine só grava a mudança mais tarde: mostra o que já foi pedido por aqui
            mudadas = feitas.get(f"{t['numero']} {t['arquivo']}", {}).get("atual", {})
            for p in t["props"]:
                p["valor"] = mudadas.get(p["chave"], p["valor"])
            monitor = next((n for n, m in enumerate(monitores)
                            if weengine.indice(monitores, m["id"]) == t["numero"]), t["numero"])
            coberto = self._cfg.tela(monitores[monitor]["id"])
            saida.append({**t, "monitor": monitor, "mudou": bool(mudadas),
                          "escondido": self._papel.precisa(monitores[monitor]["id"]) and coberto["fundo"] != "inc_we",
                          "previa": midia.publicar(f"wp{t['numero']}", t["previa"]) if t["previa"] else ""})
        return saida

    def we_definir(self, numero, chave, valor):
        total = len(desktop.monitores())
        tela = next((t for t in weengine.telas(total) if t["numero"] == int(numero)), None)
        prop = tela and next((p for p in tela["props"] if p["chave"] == chave), None)
        if not prop:
            raise ValueError("esta opção não existe neste papel")
        valor = weengine.validar(prop, valor)
        registro = self._cfg.dados.setdefault("we", {}).setdefault(f"{tela['numero']} {tela['arquivo']}",
                                                                   {"antes": {}, "atual": {}})
        registro["antes"].setdefault(chave, prop["valor"])
        registro["atual"][chave] = valor
        weengine.aplicar(tela["numero"], {chave: valor}, total)
        self._cfg.salvar()
        return True

    def we_restaurar(self, numero):
        total = len(desktop.monitores())
        tela = next((t for t in weengine.telas(total) if t["numero"] == int(numero)), None)
        registro = tela and self._cfg.dados.get("we", {}).pop(f"{tela['numero']} {tela['arquivo']}", None)
        if registro:
            weengine.aplicar(tela["numero"], registro["antes"], total)
            self._cfg.salvar()
        return self.we_estado()

    def busca_salvar(self, ajustes):
        self._cfg.dados["busca"] = limpar_busca(ajustes)
        self._cfg.salvar()
        return True

    def busca_abrir(self):
        if self._lancador:
            self._lancador.mostrar()
        return True

    def importar_do_rainmeter(self):
        achadas = biblioteca.fontes_do_rainmeter()
        if not achadas:
            raise ValueError("não achei fontes em skins do Rainmeter")
        return self._importar(achadas)

    # ---------- ajustes ----------

    def cidades(self, nome):
        try:
            return dados_vivos.procurar_cidade(str(nome))
        except (OSError, ValueError, KeyError):
            raise ValueError("não consegui buscar a cidade; confira a internet")

    def definir_cidade(self, cidade):
        self._cfg.dados["cidade"] = {"nome": str(cidade["nome"])[:120], "lat": _numero(cidade["lat"], -90, 90, 0),
                                     "lon": _numero(cidade["lon"], -180, 180, 0)}
        self._aplicar()
        return self.estado()

    def opcao(self, nome, valor):
        if nome == "tema" and valor in ("sistema", "claro", "escuro"):
            self._cfg.dados["tema"] = valor
            self._cfg.salvar()
            tema.barra_de_titulo(self._janela, valor)
        elif nome in ("pausar", "autoatualizar", "travar_widgets", "ignorar_tela_cheia"):
            self._cfg.dados[nome] = bool(valor)
            self._cfg.salvar()
        elif nome == "inicia":
            sistema.definir_inicio(bool(valor))
        elif nome == "atalho" and valor in atalho.OPCOES:
            self._cfg.dados["atalho"] = valor
            self._cfg.salvar()
            if self._lancador:
                self._lancador.trocar_atalho(valor)
        else:
            raise ValueError("opção desconhecida")
        return self.estado()

    def procurar_atualizacao(self):
        """Só consulta. Instalar é outro pedido, depois de a pessoa confirmar."""
        s = atualizacao.situacao(agora=True)
        if not s["consultou"]:
            texto = s["motivo"]
        elif not s["nova"]:
            texto = "Você já está na versão mais nova."
        else:
            texto = f"Há a versão {s['nova']}."
        return {"texto": texto, "atual": s["atual"], "nova": s["nova"], "pode_instalar": sistema.INSTALADO}

    def atualizar_agora(self):
        s = atualizacao.situacao()
        if not s["nova"] or not sistema.INSTALADO:
            return "Não há o que instalar."
        if not atualizacao.instalar(self._atualizar):
            return f"A versão {s['nova']} já está sendo baixada."
        return f"Instalando a versão {s['nova']}…"
