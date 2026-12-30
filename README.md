# WinHub

Um programa para Windows que reúne a personalização da área de trabalho. Gratuito e de código aberto.

## O que ele faz

- **Lançador** (Ctrl + Shift + Espaço): abre programas e arquivos das suas pastas, faz contas e busca na web.
- **Telas**: prévia dos seus monitores onde você arrasta e redimensiona tudo.
- **Biblioteca**: importe vídeos, GIFs e imagens (botão ou arrastando), e use os vídeos e páginas do Wallpaper Engine.
- **Editor**: brilho, contraste, saturação, desfoque, cor, velocidade do vídeo, textos e imagens sobre o papel de parede.
- **Widgets**: relógio com dia, data e hora ajustados separadamente (fonte, tamanho, espaçamento, idioma e modelos prontos), temperatura, computador (CPU, memória, placa NVIDIA, disco, rede), mercado (moedas, índices, taxas e ações), texto, imagem e mídia. Qualquer widget pode virar "liquid glass".
- **Fundos animados** próprios e 12 fontes abertas (SIL OFL, pasta `fontes`) já incluídos.
- **Busca personalizável**: tema, vidro, cores, fonte, tamanho e posição, com prévia.
- **Barra de tarefas**: opacidade, cor, cantos arredondados, barra flutuante e mais curta (diferentes com janela maximizada), opacidade com o mouse em cima e opções de comportamento do Windows.
- **Aparências**: onze fundos para os widgets (inclusive sem fundo e vidro líquido), oito desenhos para o computador e sete para o mercado.
- **Barra transparente**: com o TranslucentTB instalado, o WinHub o abre e deixa a barra só com os ícones.
- **Camadas de efeito**: chuva, neve, poeira, vaga-lumes, neblina, luz colorida e vinheta sobre qualquer fundo, na frente ou atrás dos widgets.
- **Wallpaper Engine**: deixe o papel dele ao vivo por baixo dos widgets e mude as opções que o autor liberou (camadas e cores). A troca no papel em uso ainda é experimental.
- **Claro e escuro**: o programa e o instalador seguem o modo do Windows; no programa dá para fixar um dos dois em Ajustes.
- **Comandos do Windows na busca**: bloquear, suspender, sair, reiniciar, desligar (os que encerram pedem um segundo Enter) e atalhos para as Configurações. Dá para ignorar o atalho da busca em jogo ou vídeo em tela cheia.
- **Lixeira**: o widget de computador mostra quanto há nela.
- **Atualização automática** pelos releases deste repositório (dá para desligar).

Ainda não tem: transparência só do fundo ou desfoque na barra (o Windows 11 exige injetar código no Explorer), papéis de parede do tipo "cena" do Wallpaper Engine e temperatura do processador (exigiria rodar como administrador).

## Instalar

1. Baixe o `WinHub-Instalar.exe` na página de Releases deste repositório.
2. Abra o instalador. Ele não tem assinatura digital, então o Windows pode mostrar "O Windows protegeu o computador":
   clique em **Mais informações** e **Executar assim mesmo**. Baixe somente por esta página.

Para fechar de verdade, use **Sair** no ícone perto do relógio. Para remover: Configurações do Windows, Aplicativos.

## Privacidade

Seus ajustes e o histórico do lançador ficam na pasta `dados`, no seu computador. O programa acessa a internet
para procurar atualizações no GitHub, para as cotações dos widgets de mercado (Banco Central, AwesomeAPI, Yahoo Finance), para consultar o clima da cidade que você escolher ([Open-Meteo](https://open-meteo.com), CC BY 4.0)
e quando você pede uma busca na web ou usa um papel de parede "página web".

## Para desenvolver

```powershell
pip install -r requirements.txt
python app.py
.\montar.ps1
```

Uma versão nova sai ao enviar uma etiqueta `vX.Y.Z`.

Projeto independente, sem vínculo com Wallpaper Engine, Flow Launcher, Rainmeter ou TranslucentTB.
