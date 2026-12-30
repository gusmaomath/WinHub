# Desenvolver

Precisa de Windows 10 ou 11 (com o WebView2, que já vem no 11) e Python 3.13.

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\pip install -r requirements.txt
```

```powershell
.venv\Scripts\python app\app.py
```

Feche o WinHub instalado antes: os dois usam a mesma porta.

## Montar

A barra transparente usa uma DLL em C++. Com o Visual Studio (C++) instalado, compile antes:

```powershell
.\montagem\compilar_dll.ps1
```

```powershell
.\montagem\montar.ps1 -Python .venv\Scripts\python.exe
```

Sai em `%USERPROFILE%\WinHubApp`: a pasta `WinHub` (cópia para testar) e o `WinHub-Instalar.exe`.

## Variáveis para testar ao lado do instalado

| Variável | Efeito |
| - | - |
| `WINHUB_DADOS` | usa outra pasta de ajustes |
| `WINHUB_PORTA` | usa outra porta (padrão 8761) |
| `WINHUB_TESTE` | o instalador instala nessa pasta, sem atalhos nem registro |
| `WINHUB_TEMA` | força `claro` ou `escuro` no instalador |

## Parâmetros

- Programa: `--bandeja` (abre sem janela), `--remover` (desinstala).
- Instalador: `--atualizar`, `--silencioso`, `--bandeja`.

## Cuidados

- Módulo novo entra na pasta do assunto e é importado como `from area import desktop`.
- Caminho de arquivo sai de `nucleo/caminhos`; não use `__file__` nos módulos.
- Página nova da cena precisa ser liberada na lista de `nucleo/midia`.
- Registro do programa instalado: `dados\winhub.log`.
