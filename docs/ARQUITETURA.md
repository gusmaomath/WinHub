# Arquitetura

Python com janelas WebView2 (pywebview). A lógica é Python; o que aparece na tela é HTML, CSS e JavaScript.

## Pastas

```
app/                  o programa
  app.py              ponto de entrada: janela, ícone perto do relógio, atualização
  api.py              o que a janela principal pode pedir ao Python
  nucleo/             base
  area/               área de trabalho
  pesquisa/           lançador
  informacoes/        dados dos widgets
  interface/          janela principal, busca e controle de mídia (HTML, CSS, JavaScript)
  cena/               papel de parede e widgets, desenhados atrás dos ícones
  fontes/             letras incluídas
  app.json            nome, identificador e textos do instalador (não troque id nem exe)
  versao.json         versão e repositório das atualizações
montagem/             a receita do .exe: montar.ps1, instalador, termos, ícone e propriedades
docs/                 esta documentação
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
| `nucleo/idioma` | português, inglês e espanhol: o texto em português é a chave em `idiomas.txt` (`português¦inglês¦espanhol`); as janelas recebem o dicionário por `idioma.js` |
| `cena/imagem.js` | efeitos WebGL sobre a imagem, o vídeo ou o desenho do fundo |
| `area/desktop` | monitores, camada atrás dos ícones, tela cheia |
| `area/papel` | uma janela por monitor mostrando a cena |
| `area/widgets` | controle de mídia clicável |
| `area/biblioteca` | arquivos importados e letras |
| `area/barra` | barra de tarefas |
| `area/barra_nativa` | carrega no Explorer a DLL de `app/nativo`, que deixa o fundo transparente |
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
