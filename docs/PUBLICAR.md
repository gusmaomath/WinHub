# Publicar uma versão

Publicar atualiza sozinho quem já instalou.

1. Troque o número em `app/versao.json`.
2. Faça o commit e envie a `main`.
3. Crie e envie a etiqueta, com o mesmo número:

```powershell
git tag v1.2.3
```

```powershell
git push origin v1.2.3
```

4. O GitHub monta o instalador e cria o release (alguns minutos). Confira uma vez na página de
   [releases](https://github.com/gusmaomath/WinHub/releases).

Não consulte a API do GitHub em repetição para acompanhar: ela aceita 60 pedidos por hora de cada internet, e o
programa instalado usa a mesma cota para procurar atualizações.
