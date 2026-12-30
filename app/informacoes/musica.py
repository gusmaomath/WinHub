"""O que está tocando, pelo controle de mídia do próprio Windows."""
import asyncio
import base64
import threading

_loop = None
_trava = threading.Lock()
_capa = ("", "")  # (música, imagem) para não reler a capa a cada consulta


def _rodar(corotina):
    global _loop
    with _trava:
        if _loop is None:
            _loop = asyncio.new_event_loop()
            threading.Thread(target=_loop.run_forever, daemon=True).start()
    return asyncio.run_coroutine_threadsafe(corotina, _loop).result(5)


async def _sessao():
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Gerente
    return (await Gerente.request_async()).get_current_session()


async def _imagem(referencia):
    from winrt.windows.storage.streams import Buffer, InputStreamOptions
    fluxo = await referencia.open_read_async()
    tamanho = fluxo.size
    if not 0 < tamanho < 5_000_000:
        return ""
    memoria = Buffer(tamanho)
    await fluxo.read_async(memoria, tamanho, InputStreamOptions.READ_AHEAD)
    dados = bytes(memoryview(memoria)[:memoria.length])
    tipo = "image/png" if dados.startswith(b"\x89PNG") else "image/jpeg"
    return f"data:{tipo};base64,{base64.b64encode(dados).decode()}"


async def _estado():
    global _capa
    sessao = await _sessao()
    if not sessao:
        return None
    dados = await sessao.try_get_media_properties_async()
    chave = f"{dados.title}|{dados.artist}"
    if _capa[0] != chave or not _capa[1]:
        try:
            _capa = (chave, await _imagem(dados.thumbnail) if dados.thumbnail else "")
        except OSError:
            _capa = (chave, "")
    return {"titulo": dados.title, "artista": dados.artist, "capa": _capa[1],
            "tocando": int(sessao.get_playback_info().playback_status) == 4}


async def _comandar(acao):
    sessao = await _sessao()
    if sessao:
        await {"anterior": sessao.try_skip_previous_async, "tocar": sessao.try_toggle_play_pause_async,
               "proxima": sessao.try_skip_next_async}[acao]()


def estado():
    return _rodar(_estado())


def comandar(acao):
    if acao in ("anterior", "tocar", "proxima"):
        _rodar(_comandar(acao))
