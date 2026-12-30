"""Onde ficam os arquivos, rodando pelo código ou já montado. Só este módulo sabe disso."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]  # a pasta do projeto
CONGELADO = bool(getattr(sys, "frozen", False))  # montado pelo PyInstaller
RECURSOS = Path(getattr(sys, "_MEIPASS", RAIZ))  # o que vai junto do programa
WEB = RECURSOS / "web"  # páginas, cenas e letras
BASE = Path(sys.executable).parent if CONGELADO else RAIZ  # ao lado dela fica a pasta dados
