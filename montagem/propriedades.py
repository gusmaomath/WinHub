"""Gera as propriedades que o Windows mostra no .exe: python propriedades.py <saida> <nome do .exe> <descrição>"""
import json
import sys
from pathlib import Path

projeto, saida = Path(__file__).resolve().parents[1] / "app", Path(sys.argv[1])
nome_exe, descricao = sys.argv[2], sys.argv[3]
app = json.loads((projeto / "app.json").read_text(encoding="utf-8-sig"))
versao = json.loads((projeto / "versao.json").read_text(encoding="utf-8-sig"))["versao"]
n = tuple(int(p) for p in (versao + ".0.0.0").split(".")[:4])
campos = {"CompanyName": app.get("autor", app["nome"]), "FileDescription": descricao, "FileVersion": versao,
          "InternalName": app["id"], "OriginalFilename": nome_exe, "ProductName": app["nome"],
          "ProductVersion": versao}
textos = ",".join(f"StringStruct({k!r}, {v!r})" for k, v in campos.items())
(saida / f"{Path(nome_exe).stem}.versao.txt").write_text(
    f"VSVersionInfo(ffi=FixedFileInfo(filevers={n}, prodvers={n}),\n"
    f"  kids=[StringFileInfo([StringTable('041604B0', [{textos}])]),\n"
    "        VarFileInfo([VarStruct('Translation', [1046, 1200])])])\n", encoding="utf-8")