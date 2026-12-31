"""O que os widgets mostram: computador, clima, mercado e mídia."""
import json
import threading
import time
import urllib.parse
import urllib.request

from informacoes import mercado
from informacoes import metricas
from informacoes import musica

_medidor = metricas.Medidor()
_trava = threading.Lock()
_guardado = {}  # nome -> (quando, valor)
_ocupado = set()
CODIGOS = {0: "Céu limpo", 1: "Quase limpo", 2: "Parcialmente nublado", 3: "Nublado", 45: "Neblina", 48: "Neblina",
           51: "Garoa", 53: "Garoa", 55: "Garoa", 61: "Chuva fraca", 63: "Chuva", 65: "Chuva forte",
           71: "Neve", 73: "Neve", 75: "Neve", 80: "Pancadas de chuva", 81: "Pancadas de chuva",
           82: "Temporal", 95: "Trovoada", 96: "Trovoada", 99: "Trovoada"}


def _em_cache(nome, validade, buscar):
    """Devolve o último valor na hora e renova em segundo plano quando vence."""
    with _trava:
        quando, valor = _guardado.get(nome, (0, None))
        if time.time() - quando < validade or nome in _ocupado:
            return valor
        _ocupado.add(nome)

    def renovar():
        quando = None
        try:
            novo = buscar()
        except Exception as erro:  # sem rede ou sem sensor: mantém o que tinha e tenta de novo em 1 minuto
            print(f"{nome}: {erro}", flush=True)
            novo, quando = valor, time.time() - validade + min(validade, 60)
        with _trava:
            _guardado[nome] = (quando or time.time(), novo)
            _ocupado.discard(nome)

    threading.Thread(target=renovar, daemon=True).start()
    return valor


def _json(url):
    pedido = urllib.request.Request(url, headers={"User-Agent": "WinHub"})
    with urllib.request.urlopen(pedido, timeout=10) as r:
        return json.loads(r.read(500_000))


def procurar_cidade(nome):
    q = urllib.parse.urlencode({"name": nome[:80], "count": 6, "language": "pt", "format": "json"})
    achadas = _json("https://geocoding-api.open-meteo.com/v1/search?" + q).get("results") or []
    return [{"nome": ", ".join(x for x in (c.get("name"), c.get("admin1"), c.get("country_code")) if x),
             "lat": round(c["latitude"], 2), "lon": round(c["longitude"], 2)} for c in achadas]


def _clima(cidade):
    q = urllib.parse.urlencode({"latitude": cidade["lat"], "longitude": cidade["lon"],
                                "current": "temperature_2m,relative_humidity_2m,weather_code", "timezone": "auto"})
    atual = _json("https://api.open-meteo.com/v1/forecast?" + q)["current"]
    umidade = atual.get("relative_humidity_2m")
    return {"temperatura": round(atual["temperature_2m"]), "umidade": None if umidade is None else round(umidade), "texto": CODIGOS.get(atual["weather_code"], ""),
            "cidade": cidade["nome"].split(",")[0]}


def ler(cidade, querem, cotacoes=(), itens=()):
    """`querem` são os tipos de widget na tela; `cotacoes`, os códigos salvos nos widgets de mercado."""
    dados = {}
    if "sistema" in querem:
        # sem placa NVIDIA devolve False, para a tela saber que não precisa mais esperar
        dados["sistema"] = {**_medidor.ler(), "gpu": _em_cache("gpu", 3, lambda: metricas.placa_de_video() or False)}
        # o ping só é medido quando algum widget pede
        if "ping" in itens:
            dados["sistema"]["ping"] = _em_cache("ping", 10, metricas.ping)
    if "clima" in querem and cidade:
        dados["clima"] = _em_cache(f"clima {cidade['lat']} {cidade['lon']}", 1800, lambda: _clima(cidade))
    if "mercado" in querem:
        dados["mercado"] = {c: _em_cache("m " + c, mercado.validade(c), lambda c=c: mercado.buscar(c))
                            for c in cotacoes}
    if "midia" in querem:
        dados["midia"] = _em_cache("midia", 1, musica.estado)
    return dados
