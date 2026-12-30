# WinHub

Um programa para Windows que reúne a personalização da área de trabalho. Gratuito e de código aberto.

## O que ele faz

- **Lançador** (Ctrl + Shift + Espaço): abre programas e arquivos das suas pastas, faz contas e busca na web.
- **Papel de parede** por monitor: vídeo, imagem ou página web atrás dos ícones. O vídeo pausa quando uma janela cobre o monitor.
- **Widgets** na área de trabalho: relógio, CPU e memória, e controle da música ou vídeo que está tocando. Ligue em Ajustes e arraste para o lugar.
- **Atualização automática** pelos releases deste repositório (dá para desligar).

Ainda não tem ajustes da barra de tarefas.

## Instalar

1. Baixe o `WinHub-Instalar.exe` na página de Releases deste repositório.
2. Abra o instalador. Ele não tem assinatura digital, então o Windows pode mostrar "O Windows protegeu o computador":
   clique em **Mais informações** e **Executar assim mesmo**. Baixe somente por esta página.

Para fechar de verdade, use **Sair** no ícone perto do relógio. Para remover: Configurações do Windows, Aplicativos.

## Privacidade

Seus ajustes e o histórico do lançador ficam na pasta `dados`, no seu computador. O programa acessa a internet
para procurar atualizações no GitHub e quando você pede uma busca na web ou usa um papel de parede "página web".

## Para desenvolver

```powershell
pip install -r requirements.txt
python app.py
.\montar.ps1
```

Uma versão nova sai ao enviar uma etiqueta `vX.Y.Z`.

Projeto independente, sem vínculo com Wallpaper Engine, Flow Launcher, Rainmeter ou TranslucentTB.
