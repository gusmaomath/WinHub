# Gera o programa e o instalador:  .\montar.ps1
# Saída em %USERPROFILE%\WinHubApp (caminho curto): WinHub\WinHub.exe e WinHub-Instalar.exe.
# A pasta dados da cópia de teste é mantida e nunca entra no instalador. Feche o WinHub antes.
param([string]$Python = "python", [string]$Destino = "$env:USERPROFILE\WinHubApp")
$ErrorActionPreference = "Stop"
$r = $PSScriptRoot
if (Get-Process WinHub -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$Destino\*" }) {
    throw "feche o WinHub de teste antes de montar"
}
$b = "$r\build"
New-Item -ItemType Directory -Force $b, $Destino | Out-Null
& $Python "$r\icone.py" "$b\winhub.ico"
if ($LASTEXITCODE -ne 0) { throw "o ícone falhou" }
& $Python "$r\propriedades.py" $b "WinHub.exe" "WinHub"
if ($LASTEXITCODE -ne 0) { throw "as propriedades falharam" }
& $Python "$r\propriedades.py" $b "WinHub-Instalar.exe" "Instalador do WinHub"
if ($LASTEXITCODE -ne 0) { throw "as propriedades do instalador falharam" }

$dados = "$Destino\WinHub\dados"
$guardados = "$Destino\dados-guardados"
if (Test-Path -LiteralPath $dados) {
    if (Test-Path -LiteralPath $guardados) { throw "já existe $guardados de uma montagem que falhou; confira antes" }
    Move-Item -LiteralPath $dados -Destination $guardados
}
try {
    & $Python -m PyInstaller --noconfirm --clean --noupx --windowed --name WinHub --icon "$b\winhub.ico" --version-file "$b\WinHub.versao.txt" `
      --add-data "$r\ui;ui" --add-data "$r\cena;cena" --add-data "$r\fontes;fontes" --add-data "$r\lancador.html;." --add-data "$r\versao.json;." `
      --add-data "$r\widget.html;." --collect-all winrt `
      --distpath $Destino --workpath "$b\app" --specpath "$b\app" --log-level ERROR "$r\app.py"
    if ($LASTEXITCODE -ne 0) { throw "a montagem do programa falhou" }
    # o pacote é feito agora, antes de devolver a pasta dados: nada pessoal vai nele
    & $Python -c "import shutil,sys; shutil.make_archive(sys.argv[1], 'zip', sys.argv[2])" "$b\app" "$Destino\WinHub"
    if ($LASTEXITCODE -ne 0) { throw "o pacote falhou" }
}
finally {
    if (Test-Path -LiteralPath $guardados) {
        New-Item -ItemType Directory -Force "$Destino\WinHub" | Out-Null
        Move-Item -LiteralPath $guardados -Destination $dados
    }
}
& $Python -m PyInstaller --noconfirm --clean --noupx --onefile --windowed --name WinHub-Instalar --icon "$b\winhub.ico" --version-file "$b\WinHub-Instalar.versao.txt" `
  --add-data "$b\app.zip;." --add-data "$r\versao.json;." --add-data "$r\app.json;." --add-data "$b\winhub.ico;." --add-data "$r\termos.txt;." `
  --distpath $Destino --workpath "$b\inst" --specpath "$b\inst" --log-level ERROR "$r\instalador.py"
if ($LASTEXITCODE -ne 0) { throw "a montagem do instalador falhou" }
