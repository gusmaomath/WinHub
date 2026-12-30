"""Idiomas: o texto em português é a chave. O dicionário é um só (idiomas.txt), usado aqui e nas janelas."""
import ctypes
import json
import re
from pathlib import Path

IDIOMAS = ("pt", "en", "es")
_escolha = "auto"


def _ler():
    tabela = {}
    for linha in (Path(__file__).with_name("idiomas.txt")).read_text(encoding="utf-8").splitlines():
        partes = linha.split("¦")
        if len(partes) == 3 and not linha.startswith("#"):
            tabela[partes[0]] = {"en": partes[1], "es": partes[2]}
    return tabela


TABELA = _ler()


def definir(escolha):
    global _escolha
    _escolha = escolha if escolha in IDIOMAS else "auto"


def atual():
    if _escolha != "auto":
        return _escolha
    lingua = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
    return {0x16: "pt", 0x0A: "es"}.get(lingua, "en")


def _padroes():
    """Frases com trechos variáveis, das mais específicas para as mais gerais."""
    saida = []
    for chave in sorted((c for c in TABELA if re.search(r"\{\w+\}", c)),
                        key=lambda c: -len(re.sub(r"\{\w+\}", "", c))):
        partes = re.split(r"\{(\w+)\}", chave)
        regra = "".join(re.escape(p) if n % 2 == 0 else "(.+?)" for n, p in enumerate(partes))
        saida.append((re.compile(f"^{regra}$", re.S), partes[1::2], chave))
    return saida


PADROES = _padroes()


def tr(texto):
    lingua = atual()
    if lingua == "pt":
        return texto
    if texto in TABELA:
        return TABELA[texto][lingua]
    for regra, nomes, chave in PADROES:
        achado = regra.match(texto)
        if achado:
            valores = {n: tr(v) if n.startswith("t") else v for n, v in zip(nomes, achado.groups())}
            return re.sub(r"\{(\w+)\}", lambda m: valores[m[1]], TABELA[chave][lingua])
    return texto


_JS = r"""(() => {
const IDIOMA = %s, TABELA = %s, PADROES = %s;
window.IDIOMA = IDIOMA;
window.tr = function tr(s) {
  if (typeof s !== "string" || IDIOMA === "pt") return s;
  const miolo = s.trim();
  if (!/[A-Za-zÀ-ú]{2}/.test(miolo)) return s;
  let r = TABELA[miolo];
  if (r === undefined) for (const [regra, nomes, alvo] of PADROES) {
    const m = miolo.match(new RegExp(regra, "s"));
    if (!m) continue;
    r = alvo.replace(/\{(\w+)\}/g, (_, n) => { const v = m[nomes.indexOf(n) + 1]; return n.startsWith("t") ? tr(v) : v; });
    break;
  }
  if (r === undefined) return s;
  return s.replace(miolo, () => r);
};
window.traduzirPagina = function (raiz) {
  if (IDIOMA === "pt") return;
  const andar = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT);
  for (let n; (n = andar.nextNode());)
    if (!/^(SCRIPT|STYLE)$/.test(n.parentElement.tagName)) n.textContent = tr(n.textContent);
  for (const nome of ["title", "placeholder", "data-titulo", "data-sub"])
    raiz.querySelectorAll(`[${nome}]`).forEach(e => e.setAttribute(nome, tr(e.getAttribute(nome))));
};
document.documentElement.lang = IDIOMA === "pt" ? "pt-BR" : IDIOMA;
})();
"""


def script():
    """O idioma.js que as janelas carregam, já com o dicionário do idioma em uso."""
    lingua = atual()
    tabela = {} if lingua == "pt" else {c: v[lingua] for c, v in TABELA.items()}
    padroes = [] if lingua == "pt" else [(r.pattern, n, TABELA[c][lingua]) for r, n, c in PADROES]
    return _JS % tuple(json.dumps(x, ensure_ascii=False) for x in (lingua, tabela, padroes))
