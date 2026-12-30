"""Onde ficam os arquivos, rodando pelo código ou já montado. Só este módulo sabe disso."""
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]  # a pasta app
CONGELADO = bool(getattr(sys, "frozen", False))  # montado pelo PyInstaller
RECURSOS = Path(getattr(sys, "_MEIPASS", APP))  # o que vai junto do programa
INTERFACE = RECURSOS / "interface"  # as páginas
CENA = RECURSOS / "cena"  # papel de parede e widgets
PASTA_FONTES = RECURSOS / "fontes"  # letras incluídas
BASE = Path(sys.executable).parent if CONGELADO else APP.parent  # ao lado dela fica a pasta dados
