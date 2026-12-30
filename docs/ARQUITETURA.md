# Arquitetura

Python com janelas WebView2 (pywebview). A lógica é Python; o que aparece na tela é HTML, CSS e JavaScript.

## Pastas

```
codigo/               Python do programa
  app.py              ponto de entrada: janela, ícone perto do relógio, atualização
  api.py              o que a janela principal pode pedir ao Python
  nucleo/             base
  area/               área de trabalho
  pesquisa/           lançador
  informacoes/        dados dos widgets
web/                  o que aparece na tela
  ui/                 janela principal (app.html, app.js, app.css, tokens.css)
  cena/               papel de parede e widgets, desenhados atrás dos ícones
  fontes/             letras incluídas
  lancador.html       janela da busca
  widget.html         controle de mídia
instalador/           instalador.py e termos de uso
montagem/             ícone e propriedades do .exe
docs/                 esta documentação
montar.ps1            gera o programa e o instalador
app.json              nome, identificador e textos do instalador (não troque id nem exe)
versao.json           versão e repositório das atualizações
```

## Módulos

| Módulo | Faz |
| - | - |
| `nucleo/caminhos` | único lugar que sabe onde os arquivos estão, rodando pelo código ou montado |
| `nucleo/config` | ajustes em `dados/config.json` e conversão de versões antigas |
| `nucleo/midia` | servidor local, só de leitura: cena, biblioteca, letras e dados dos widgets |
| `nucleo/atualizacao` | procura e baixa a versão nova, conferindo o SHA-256 |
| `nucleo/sistema` | iniciar com o Windows e desinstalar |
| `nucleo/tema` | claro ou escuro |
| `area/desktop` | monitores, camada atrás dos ícones, tela cheia |
| `area/papel` | uma janela por monitor mostrando a cena |
| `area/widgets` | controle de mídia clicável |
| `area/biblioteca` | arquivos importados e letras |
| `area/barra` | barra de tarefas |
| `area/weengine` | camadas do Wallpaper Engine, pela linha de comando oficial dele |
| `pesquisa/lancador` | janela da busca |
| `pesquisa/busca` | programas, arquivos, contas e web |
| `pesquisa/atalho` | atalho global |
| `pesquisa/icones` | ícones do Windows |
| `pesquisa/calculadora` | contas, sem executar o texto digitado |
| `informacoes/dados_vivos` | reúne o que os widgets mostram |
| `informacoes/metricas` | uso do computador |
| `informacoes/mercado` | cotações |
| `informacoes/musica` | o que está tocando |

## Como as partes conversam

- A janela principal chama o Python pela classe `Api` (`api.py`).
- O papel de parede não usa essa ponte: lê `cena.json` e `dados` no servidor local de `nucleo/midia`.
- Páginas de terceiros (papéis "web") saem por outro nome de host e outra chave, então não leem a cena nem os dados.
- A porta do servidor também impede duas cópias do programa abertas.
- Os ajustes e os arquivos da pessoa ficam em `dados`, que nunca entra no instalador nem no Git.

## Atualização

`app.py` consulta o último release ao abrir e de hora em hora, baixa o instalador, confere e o chama com
`--atualizar`. O instalador extrai a versão nova sobre a antiga, apaga de `_internal` o que sobrou e reabre o
programa. A pasta `dados` é mantida.
