"""Ícone que o Windows mostra para um programa ou arquivo, como PNG em data URL."""
import base64
import ctypes
import io
import uuid
from ctypes import wintypes as w

from PIL import Image

_shell = ctypes.WinDLL("shell32")
_gdi = ctypes.WinDLL("gdi32")
_user = ctypes.WinDLL("user32")
_ole = ctypes.WinDLL("ole32")
_IID = (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID("bcc18b79-ba16-442f-80c4-8a59c30c463b").bytes_le)


class _Cabecalho(ctypes.Structure):
    _fields_ = [("tamanho", w.DWORD), ("largura", w.LONG), ("altura", w.LONG), ("planos", w.WORD),
                ("bits", w.WORD), ("compressao", w.DWORD), ("imagem", w.DWORD), ("x", w.LONG), ("y", w.LONG),
                ("usadas", w.DWORD), ("importantes", w.DWORD)]


_shell.SHCreateItemFromParsingName.argtypes = [w.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p,
                                               ctypes.POINTER(ctypes.c_void_p)]
_gdi.GetDIBits.argtypes = [w.HDC, w.HBITMAP, w.UINT, w.UINT, ctypes.c_void_p, ctypes.c_void_p, w.UINT]
_gdi.DeleteObject.argtypes = [w.HGDIOBJ]
_user.GetDC.restype, _user.GetDC.argtypes = w.HDC, [w.HWND]
_user.ReleaseDC.argtypes = [w.HWND, w.HDC]


def icone(alvo, lado=32):
    """`alvo` é um caminho ou shell:AppsFolder\\<id>. Devolve "" se o Windows não tiver imagem."""
    _ole.CoInitialize(None)
    item = ctypes.c_void_p()
    try:
        if _shell.SHCreateItemFromParsingName(alvo, None, _IID, ctypes.byref(item)) or not item:
            return ""
        tabela = ctypes.cast(item, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        pegar = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, w.SIZE, ctypes.c_int,
                                   ctypes.POINTER(w.HBITMAP))(tabela[3])
        soltar = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(tabela[2])
        mapa = w.HBITMAP()
        erro = pegar(item, w.SIZE(lado, lado), 0x4, ctypes.byref(mapa))  # só o ícone, sem miniatura
        soltar(item)
        if erro or not mapa:
            return ""
        try:
            return _png(mapa, lado)
        finally:
            _gdi.DeleteObject(mapa)
    finally:
        _ole.CoUninitialize()


def _png(mapa, lado):
    cab = _Cabecalho(ctypes.sizeof(_Cabecalho), lado, -lado, 1, 32)
    pontos = (ctypes.c_ubyte * (lado * lado * 4))()
    tela = _user.GetDC(None)
    lidas = _gdi.GetDIBits(tela, mapa, 0, lado, pontos, ctypes.byref(cab), 0)
    _user.ReleaseDC(None, tela)
    if not lidas:
        return ""
    img = Image.frombuffer("RGBA", (lado, lado), bytes(pontos), "raw", "BGRA", 0, 1)
    if img.getextrema()[3][1] == 0:  # ícone antigo, sem transparência
        img.putalpha(255)
    saida = io.BytesIO()
    img.save(saida, "PNG")
    return "data:image/png;base64," + base64.b64encode(saida.getvalue()).decode()
