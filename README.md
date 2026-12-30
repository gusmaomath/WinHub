# WinHub

Personalização da área de trabalho do Windows em um programa só. Gratuito e de código aberto.

## Instalar

1. Baixe o `WinHub-Instalar.exe` na [última versão](https://github.com/gusmaomath/WinHub/releases/latest).
2. Abra o arquivo. Ele não tem assinatura digital: se aparecer "O Windows protegeu o computador", clique em
   **Mais informações** e **Executar assim mesmo**. Baixe somente por essa página.

O programa fica no ícone perto do relógio. **Sair** fecha de verdade; para remover, use Configurações do Windows,
Aplicativos. As atualizações chegam sozinhas (dá para desligar em Ajustes).

## Primeiros passos

1. Em **Biblioteca**, escolha um fundo ou importe um vídeo seu.
2. Em **Telas**, arraste o relógio e os outros widgets para onde quiser.
3. Aperte `Ctrl + Shift + Espaço` para experimentar a busca.

## O que ele faz

| Onde | Para que serve |
| - | - |
| **Telas** | Prévia dos seus monitores: arraste e redimensione papel de parede e widgets |
| **Biblioteca** | Vídeos, GIFs e imagens seus, fundos animados e os vídeos e páginas do Wallpaper Engine |
| **Editor** | Filtros, velocidade do vídeo, textos e imagens sobre o fundo |
| **Wallpaper Engine** | Liga, desliga e recolore as camadas que o autor do papel liberou (experimental) |
| **Barra de tarefas** | Opacidade, cor, cantos, barra flutuante e opções do Windows |
| **Lançador** | `Ctrl + Shift + Espaço`: programas, arquivos, contas, web e comandos do Windows |
| **Ajustes** | Claro ou escuro, início com o Windows e atualização |

**Widgets:** relógio, temperatura, computador (CPU, memória, NVIDIA, disco, rede, lixeira), mercado, texto, imagem
e controle de mídia. Cada um tem várias aparências, incluindo vidro líquido e sem fundo; a busca também tem
o visual editável, e há 12 letras incluídas. **Efeitos:** chuva, neve, poeira, vaga-lumes, neblina, luz colorida e vinheta.

## Limites

- Barra totalmente transparente no Windows 11 exige código dentro do Explorer, o que o WinHub não faz. Com o
  [TranslucentTB](https://github.com/TranslucentTB/TranslucentTB) instalado, ele o abre para você.
- Papéis do tipo "cena" do Wallpaper Engine não são reproduzidos.
- Não mostra a temperatura do processador (exigiria rodar como administrador).

## Problemas comuns

| Problema | O que fazer |
| - | - |
| "Já está aberto" | Use o ícone perto do relógio |
| Barra não fica totalmente transparente | Veja os limites acima: instale o TranslucentTB |
| Não achou atualização | O GitHub limita consultas por hora; a mensagem diz quando tentar de novo |

## Privacidade

Ajustes e histórico ficam na pasta `dados`, no seu computador. O programa usa a internet para:

- procurar atualizações no GitHub;
- cotações dos widgets de mercado (Banco Central, AwesomeAPI, Yahoo Finance);
- o clima da cidade escolhida ([Open-Meteo](https://open-meteo.com), CC BY 4.0);
- buscas na web e papéis do tipo "página web", quando você pede.

## Desenvolvimento

- [Arquitetura](docs/ARQUITETURA.md): as pastas e como as partes conversam
- [Desenvolver](docs/DESENVOLVER.md): rodar, montar e testar
- [Publicar](docs/PUBLICAR.md): lançar uma versão

Projeto independente, sem vínculo com Wallpaper Engine, Flow Launcher, Rainmeter ou TranslucentTB.
Licença em [LICENSE](LICENSE); as letras em `app/fontes` usam SIL OFL.
