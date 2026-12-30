"""Ajustes em dados/config.json, ao lado do programa."""
import json
import os
import sys
from pathlib import Path

BASE = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
DADOS = BASE / "dados"
ARQUIVO = DADOS / "config.json"


class Config:
    def __init__(self):
        DADOS.mkdir(parents=True, exist_ok=True)
        self.dados = {"papel": {}, "pausar": True, "atalho": "ctrl+shift+space", "autoatualizar": True}
        self.dados["travar_widgets"] = False
        self.dados["widgets"] = {}
        try:
            self.dados.update(json.loads(ARQUIVO.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
        for nome in ("relogio", "sistema", "midia"):  # ajustes de versões antigas não têm estas chaves
            self.dados["widgets"].setdefault(nome, {"ligado": False})

    def salvar(self):
        novo = ARQUIVO.with_suffix(".novo")
        novo.write_text(json.dumps(self.dados, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(novo, ARQUIVO)
