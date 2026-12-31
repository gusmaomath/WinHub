"""Funções que só a janela do programa enxerga."""
import copy
import re
import shutil
import time
from pathlib import Path

import webview

from pesquisa import atalho
from nucleo import atualizacao
from area import barra
from area import biblioteca
from area import bloqueio
from nucleo import config
from nucleo import idioma
from informacoes import dados_vivos
from area import desktop
from informacoes import mercado
from nucleo import midia
from area import papel
from nucleo import sistema
from nucleo import tema
from area import widgets

TIPOS = ("relogio", "sistema", "clima", "texto", "imagem", "mercado")
ITENS_DO_SISTEMA = ("cpu", "memoria", "gpu", "gpu_temp", "vram", "disco", "rede", "ligado", "bateria", "lixeira",
                    "cpu_clock", "ram_clock", "gpu_clock", "vram_clock", "gpu_watts", "gpu_fan", "disco_atividade", "disco_leitura", "disco_gravacao", "processos", "ping")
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


EFEITOS = ("chuva", "neve", "poeira", "vagalumes", "neblina", "luz", "vinheta",
           "brasas", "folhas", "fumaca", "relampago", "raios", "granulado",
           "estrelas", "respingos", "bolhas", "faiscas")
# mexem na própria imagem do fundo (cena/imagem.js)
EFEITOS_NA_IMAGEM = ("ondulacao", "ondas", "causticas", "balanco", "tremor", "redemoinho", "lente", "cromatica", "desfoque",
                     "zoom_borrado", "resplendor", "brilho_passa", "cintilar", "iluminacao", "matiz", "pulso", "vhs")


def limpar_efeito(e):
    if e.get("tipo") in EFEITOS_NA_IMAGEM:
        return {"id": str(e.get("id") or config.novo_id())[:20], "tipo": e["tipo"], "ligado": bool(e.get("ligado", True)),
                "frente": False, "cor": _cor(e.get("cor")), "forca": _numero(e.get("forca"), 0, 100, 50),
                "velocidade": _numero(e.get("velocidade"), 0, 300, 100), "escala": _numero(e.get("escala"), 10, 400, 100),
                "angulo": _numero(e.get("angulo"), -180, 180, 0), "area": _escolha(e.get("area"), ("tudo", "base", "topo", "circulo")),
                "ax": _numero(e.get("ax"), 0, 100, 50), "ay": _numero(e.get("ay"), 0, 100, 50),
                "raio": _numero(e.get("raio"), 5, 150, 40), "suave": _numero(e.get("suave"), 0, 100, 30),
                "escuro": _numero(e.get("escuro"), 0, 100, 0), "altura": _numero(e.get("altura"), 0, 100, 40)}
    if e.get("tipo") not in EFEITOS:
        raise ValueError("efeito desconhecido")
    return {"id": str(e.get("id") or config.novo_id())[:20], "tipo": e["tipo"], "ligado": bool(e.get("ligado", True)),
            "frente": bool(e.get("frente")), "cor": _cor(e.get("cor")), "opacidade": _numero(e.get("opacidade"), 0, 100, 60),
            "quantidade": _numero(e.get("quantidade"), 1, 100, 50), "velocidade": _numero(e.get("velocidade"), 10, 300, 100),
            "tamanho": _numero(e.get("tamanho"), 20, 300, 100), "angulo": _numero(e.get("angulo"), -45, 45, 10)}


MOLDURAS = ("nenhum", "vidro", "cristal", "fosco", "escuro", "claro", "solido", "gradiente", "contorno", "neon", "linha")
ESTILOS_DO_SISTEMA = ("linhas", "numero", "anel", "arco", "segmentos", "historico", "colunas", "texto")
ESTILOS_DO_MERCADO = ("lista", "cartoes", "chips", "destaque", "colunas", "letreiro", "texto")


TEXTOS_COM_FONTE = ("temperatura", "descricao", "titulo", "artista", "rotulo", "valor", "detalhe", "variacao")


def limpar_elemento(e):
    """Só guarda o que o programa conhece, com valores dentro dos limites."""
    if e.get("tipo") not in TIPOS:
        raise ValueError("elemento desconhecido")
    limpo = {"id": str(e.get("id") or config.novo_id())[:20], "tipo": e["tipo"],
             "x": _numero(e.get("x"), 0, 100, 50), "y": _numero(e.get("y"), 0, 100, 50),
             "tamanho": _numero(e.get("tamanho"), 0.8, 90, 4), "opacidade": _numero(e.get("opacidade"), 0.05, 1, 1),
             "fonte": str(e.get("fonte") or "Segoe UI")[:120], "cor": str(e.get("cor") or "#ffffff")[:9]}
    for chave in ("cartao", "sombra", "segundos", "data", "formato12", "cores_variacao", "umidade"):
        if chave in e:
            limpo[chave] = bool(e[chave])
    if isinstance(e.get("fontes"), dict):  # fonte própria de cada texto do widget
        limpo["fontes"] = {c: str(e["fontes"][c])[:120] for c in TEXTOS_COM_FONTE if e["fontes"].get(c)}
    # tamanho da caixa em % do monitor (0 = automático), sem mexer no tamanho das letras
    for chave in ("largura", "altura"):
        if _numero(e.get(chave), 0, 100, 0):
            limpo[chave] = _numero(e[chave], 2, 100, 0)
    if "travado" in e:
        limpo["travado"] = bool(e["travado"])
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
        codigos = [mercado.valido(c) for c in e.get("ativos", [])[:30]]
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


def limpar_opcoes(o):
    """Só número, sim/não, cor ou palavra curta chegam ao desenho."""
    saida = {}
    for chave, v in list(dict(o or {}).items())[:20]:
        if not re.fullmatch(r"[a-z0-9_]{1,30}", str(chave)):
            continue
        if isinstance(v, bool):
            saida[chave] = v
        elif isinstance(v, (int, float)):
            saida[chave] = _numero(v, 0, 1000, 0)
        elif re.fullmatch(r"#[0-9a-fA-F]{6}|[a-z]{1,20}", str(v)):
            saida[chave] = str(v)
    return saida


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
            "monitor": str(b.get("monitor") or "")[:80], "pos_x": int(_numero(b.get("pos_x"), 0, 100, p["pos_x"])),
            "pos_y": int(_numero(b.get("pos_y"), 0, 100, p["pos_y"])),
            "icones": bool(b.get("icones", True)), "dica": str(b.get("dica") or "")[:60]}

class Api:
    def __init__(self, cfg, modulo_papel, cartao, lancador=None, modulo_barra=None):
        self._cfg, self._papel, self._cartao, self._lancador = cfg, modulo_papel, cartao, lancador
        self._trocar_idioma = None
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
                "grupo": self._cfg.dados["grupo_de"].get(item["id"], ""),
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
        return {"monitores": telas_windows, "telas": telas, "grupos": cfg["grupos"],
                "biblioteca": [self._item(i) for i in cfg["biblioteca"] + [self._cfg.item(x["id"]) for x in config.INCLUIDOS]],
                "busca": {**config.BUSCA, **cfg["busca"]}, "busca_estilos": config.ESTILOS_BUSCA, "mercado_opcoes": mercado.opcoes(),
                "busca_url": f"{midia.BASE}/busca/lancador.html?previa=1",
                "idioma": self._cfg.dados.get("idioma", "auto"),
                "fontes_incluidas": biblioteca.fontes_incluidas(),
                "fundo_windows": {m["id"]: papel.fundo_windows(m["id"]) for m in telas_windows},
                "cena_url": f"{midia.BASE}/cena/cena.html?editar=1", "fontes_url": f"{midia.BASE}/fontes/",
                "fontes": self._fontes, "fontes_importadas": biblioteca.fontes_importadas(),
                "midia": cfg["midia"], "cidade": cfg["cidade"], "pausar": cfg["pausar"],
                "travar_widgets": cfg["travar_widgets"], "autoatualizar": cfg["autoatualizar"],
                "tema": cfg["tema"], "cor_destaque": cfg.get("cor_destaque", ""), "ignorar_tela_cheia": cfg["ignorar_tela_cheia"],
                "atalho": cfg["atalho"], "atalhos": {k: v[2] for k, v in atalho.OPCOES.items()},
                "atalho_erro": self._lancador.atalho.erro if self._lancador else "",
                "inicia": sistema.inicia_com_windows(), "versao": atualizacao.versao()[0]}

    def _aplicar(self):
        self._cfg.salvar()
        self._papel.aplicar()

    # ---------- telas ----------

    def tela_de_bloqueio(self, monitor):
        with self._papel.trava:
            item = self._papel.janelas.get(str(monitor))
        if not item or item["aovivo"]:
            raise ValueError("Escolha um fundo do WinHub neste monitor primeiro.")
        bloqueio.usar(item["janela"])
        return "Pronto: o fundo está na tela de bloqueio."


    def salvar_tela(self, monitor, tela):
        atual = self._cfg.tela(str(monitor))
        fundo = tela.get("fundo")
        atual.update(fundo=fundo if self._cfg.item(fundo) else None,
                     encaixe=tela.get("encaixe") if tela.get("encaixe") in ("cover", "contain", "fill") else "cover",
                     zoom=_numero(tela.get("zoom"), 1, 4, 1), px=_numero(tela.get("px"), 0, 100, 50),
                     py=_numero(tela.get("py"), 0, 100, 50),
                     elementos=[limpar_elemento(e) for e in tela.get("elementos", [])[:80]],
                     efeitos=[limpar_efeito(e) for e in tela.get("efeitos", [])[:20]])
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
        filtro = f"{idioma.tr(rotulo)} ({';'.join('*' + e for e in sorted(extensoes))})"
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
        self._cfg.dados["grupo_de"].pop(str(ident), None)
        self._cfg.salvar()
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
        if item["ajustes"].get("opcoes"):
            limpos["opcoes"] = item["ajustes"]["opcoes"]
        efeitos = ajustes.get("efeitos")
        if efeitos is None:
            efeitos = ajustes.get("luzes")  # nome usado na versão anterior
        if efeitos:
            limpos["efeitos"] = [limpar_efeito(e) for e in efeitos[:20]]
        ids = [limpar_elemento(e) for e in camadas[:20] if e.get("tipo") in ("texto", "imagem")]
        item.update(nome=str(nome)[:80] or item["nome"], ajustes=limpos, camadas=ids)
        self._aplicar()
        return self.estado()

    def definir_opcoes(self, ident, opcoes):
        """Cores e controles de um fundo animado."""
        item = self._cfg.item(ident)
        if not item or item["tipo"] != "animado":
            raise ValueError("este fundo não tem opções")
        limpas = limpar_opcoes(opcoes)
        if str(ident).startswith("inc_"):
            self._cfg.dados.setdefault("opcoes_incluidos", {})[ident] = limpas
        else:
            item["ajustes"]["opcoes"] = limpas
        self._aplicar()
        return True

    def duplicar(self, ident):
        item = self._cfg.item(ident)
        if not item:
            raise ValueError("item não encontrado")
        base = re.sub(r" \(cópia(?: \d+)?\)$", "", item["nome"])  # cópia de cópia não vira "(cópia) (cópia)"
        usados = {i["nome"] for i in self._cfg.dados["biblioteca"]}
        nome, n = base + " (cópia)", 1
        while nome in usados:
            n += 1
            nome = f"{base} (cópia {n})"
        copia = {**item, "id": config.novo_id(), "nome": nome,
                 "ajustes": copy.deepcopy(item["ajustes"]), "camadas": [dict(c) for c in item["camadas"]]}
        self._cfg.dados["biblioteca"].append(copia)
        grupo = self._cfg.dados["grupo_de"].get(str(ident))
        if grupo:
            self._cfg.dados["grupo_de"][copia["id"]] = grupo
        self._cfg.salvar()
        return {"estado": self.estado(), "id": copia["id"]}

    def renomear(self, ident, nome):
        item = self._cfg.item(ident)
        nome = str(nome).strip()[:80]
        if not item or str(ident).startswith("inc_") or not nome:
            raise ValueError("não dá para renomear este item")
        item["nome"] = nome
        self._cfg.salvar()
        return self.estado()

    # ---------- bibliotecas criadas pela pessoa ----------

    def grupo_criar(self, nome):
        nome, grupos = str(nome).strip()[:40], self._cfg.dados["grupos"]
        if not nome or nome in grupos:
            raise ValueError("escolha um nome que ainda não exista")
        grupos.append(nome)
        self._cfg.salvar()
        return self.estado()

    def grupo_mudar(self, nome, novo):
        """Renomeia a biblioteca; sem nome novo, ela é desfeita e os itens continuam."""
        nome, novo = str(nome), str(novo).strip()[:40]
        dados = self._cfg.dados
        if nome not in dados["grupos"] or (novo and novo != nome and novo in dados["grupos"]):
            raise ValueError("escolha um nome que ainda não exista")
        dados["grupos"] = [novo if g == nome else g for g in dados["grupos"] if novo or g != nome]
        dados["grupo_de"] = {k: novo if g == nome else g for k, g in dados["grupo_de"].items() if novo or g != nome}
        self._cfg.salvar()
        return self.estado()

    def item_grupo(self, ident, grupo):
        if not self._cfg.item(ident) or (grupo and grupo not in self._cfg.dados["grupos"]):
            raise ValueError("item não encontrado")
        if grupo:
            self._cfg.dados["grupo_de"][str(ident)] = str(grupo)
        else:
            self._cfg.dados["grupo_de"].pop(str(ident), None)
        self._cfg.salvar()
        return self.estado()

    # ---------- barra de tarefas, busca e fontes ----------

    def barra_estado(self):
        return {"ajustes": self._cfg.dados["barra"], "windows": barra.comportamento(),
                "aviso": self._barra.aviso if self._barra else ""}

    def barra_salvar(self, ajustes, ver=None):
        self._cfg.dados["barra"] = limpar_barra(ajustes)
        self._cfg.salvar()
        if self._barra:
            if ver in ("area", "janela"):
                self._barra.ver = (ver, time.monotonic() + 8)
            self._barra.aplicar()
        return self.barra_estado()

    def barra_opcao(self, nome, valor):
        barra.definir(str(nome), valor)
        return self.barra_estado()

    def busca_salvar(self, ajustes):
        self._cfg.dados["busca"] = limpar_busca(ajustes)
        self._cfg.salvar()
        return True

    def busca_abrir(self):
        if self._lancador:
            self._lancador.mostrar()
        return True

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
        if nome == "idioma" and valor in ("auto", *idioma.IDIOMAS):
            self._cfg.dados["idioma"] = valor
            self._cfg.salvar()
            idioma.definir(valor)
            if self._trocar_idioma:
                self._trocar_idioma()
        elif nome == "cor_destaque" and (valor == "" or re.fullmatch(r"#[0-9a-fA-F]{6}", str(valor))):
            self._cfg.dados["cor_destaque"] = valor
            self._cfg.salvar()
        elif nome == "tema" and valor in ("sistema", "claro", "escuro"):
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
