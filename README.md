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
| **Biblioteca** | Vídeos, GIFs e imagens seus, e fundos animados com cores e controles |
| **Editor** | Filtros, velocidade do vídeo, textos e imagens sobre o fundo |
| **Barra de tarefas** | Opacidade, cor, cantos, barra flutuante e opções do Windows |
| **Lançador** | `Ctrl + Shift + Espaço`: programas, arquivos, contas, web e comandos do Windows |
| **⚙ Ajustes** (no cabeçalho) | Idioma (português, inglês ou espanhol), claro ou escuro, cor dos botões, início com o Windows e atualização |

Em **Telas** há também camadas de efeito: chuva, neve, poeira, vaga-lumes, neblina, luz colorida, vinheta, brasas, folhas, fumaça, relâmpago, raios de luz, granulado, estrelas, respingos, bolhas e faíscas. Outras mexem na própria imagem do fundo (ondulação de água, ondas, tremor, ponto de luz, desfoque, VHS e mais), na imagem toda ou só numa área.

**Widgets:** relógio, temperatura, computador (CPU, memória, NVIDIA, disco, rede, lixeira), mercado, texto, imagem
e controle de mídia. Cada um tem várias aparências, incluindo vidro líquido e sem fundo; a busca também tem
o visual editável, e há 12 letras incluídas. **Efeitos:** chuva, neve, poeira, vaga-lumes, neblina, luz colorida e vinheta.

## Limites

- A barra transparente carrega um componente do WinHub dentro do Explorer: antivírus ou anti-cheat podem estranhar,
  e outro programa que mexa na barra impede o efeito.
- Não mostra a temperatura do processador (exigiria rodar como administrador).

## Problemas comuns

| Problema | O que fazer |
| - | - |
| "Já está aberto" | Use o ícone perto do relógio |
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

Projeto independente, sem vínculo com a Microsoft.
Licença em [LICENSE](LICENSE); as letras em `app/fontes` usam SIL OFL.
