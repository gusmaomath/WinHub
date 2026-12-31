"""Cotações de fontes públicas sem chave (as mesmas do Stream Hub).

Banco Central (Selic, IPCA, CDI), AwesomeAPI (moedas) e Yahoo Finance (bolsa,
interface não oficial). Só saem do PC o código da série, da moeda ou da ação.
Os valores podem chegar com atraso: servem para acompanhar, não para operar.
"""
import json
import re
import urllib.parse
import urllib.request

BC = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{}/dados/ultimos/1?formato=json"
TAXAS = {"selic": (432, "Selic a.a."), "cdi": (4389, "CDI a.a."), "ipca": (433, "IPCA mês"),
         "ipca12": (13522, "IPCA 12m"), "igpm": (189, "IGP-M mês"), "poupanca": (195, "Poupança mês")}
MOEDAS = {"dolar": ("USD-BRL", "Dólar"), "euro": ("EUR-BRL", "Euro"), "libra": ("GBP-BRL", "Libra"),
          "peso": ("ARS-BRL", "Peso arg."), "btc": ("BTC-BRL", "Bitcoin"), "eth": ("ETH-BRL", "Ethereum"),
          "sol": ("SOL-BRL", "Solana"), "bnb": ("BNB-BRL", "BNB"), "xrp": ("XRP-BRL", "XRP"),
          "doge": ("DOGE-BRL", "Dogecoin")}
INDICES = {"ibov": ("^BVSP", "Ibovespa"), "ifix": ("IFIX.SA", "IFIX"), "sp500": ("^GSPC", "S&P 500"),
           "nasdaq": ("^IXIC", "Nasdaq"), "dow": ("^DJI", "Dow Jones"), "ouro": ("GC=F", "Ouro US$"),
           "petroleo": ("BZ=F", "Brent US$"), "prata": ("SI=F", "Prata US$"), "vix": ("^VIX", "VIX")}
CODIGO = re.compile(r"[A-Z0-9.^=-]{1,14}")


def opcoes():
    return [[c, n] for c, (_, n) in {**MOEDAS, **INDICES, **TAXAS}.items()]


def valido(codigo):
    """'dolar', 'ibov'... ou 'acao:PETR4'. Devolve o código limpo ou ''."""
    codigo = str(codigo).strip()
    if codigo in MOEDAS or codigo in INDICES or codigo in TAXAS:
        return codigo
    if codigo.lower().startswith("acao:"):
        s = codigo[5:].strip().upper()
        if CODIGO.fullmatch(s):
            return "acao:" + s
    return ""


def numero(v, casas=2):
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _baixar(endereco):
    pedido = urllib.request.Request(endereco, headers={"User-Agent": "Mozilla/5.0 WinHub",
                                                       "Accept": "application/json"})
    with urllib.request.urlopen(pedido, timeout=10) as r:
        return json.loads(r.read(2_000_000))


def _yahoo(simbolo):
    d = _baixar("https://query1.finance.yahoo.com/v8/finance/chart/"
                f"{urllib.parse.quote(simbolo)}?range=1d&interval=1d")["chart"]["result"][0]["meta"]
    preco = float(d["regularMarketPrice"])
    anterior = float(d.get("chartPreviousClose") or d.get("previousClose") or preco)
    return preco, (preco / anterior - 1) * 100 if anterior else 0.0, str(d.get("currency", ""))


def validade(codigo):
    return 3600 if codigo in TAXAS else 90


def buscar(codigo):
    """{"nome", "valor", "variacao"} prontos para mostrar."""
    if codigo in TAXAS:
        serie, nome = TAXAS[codigo]
        return {"nome": nome, "valor": numero(float(_baixar(BC.format(serie))[0]["valor"])) + "%", "variacao": None}
    if codigo in MOEDAS:
        par, nome = MOEDAS[codigo]
        d = _baixar(f"https://economia.awesomeapi.com.br/json/last/{par}")[par.replace("-", "")]
        v = float(d["bid"])
        return {"nome": nome, "valor": "R$ " + numero(v, 4 if v < 1 else 0 if v >= 10_000 else 2),
                "variacao": float(d["pctChange"])}
    if codigo in INDICES:
        simbolo, nome = INDICES[codigo]
        preco, variacao, _ = _yahoo(simbolo)
        return {"nome": nome, "valor": numero(preco, 0 if preco >= 1000 else 2), "variacao": variacao}
    simbolo = codigo[5:]
    nome = simbolo
    if re.fullmatch(r"[A-Z]{4}\d{1,2}", simbolo):  # ação brasileira
        simbolo += ".SA"
    preco, variacao, moeda = _yahoo(simbolo)
    cifra = {"BRL": "R$ ", "USD": "US$ ", "EUR": "€ "}.get(moeda, "")
    return {"nome": nome, "valor": cifra + numero(preco), "variacao": variacao}
