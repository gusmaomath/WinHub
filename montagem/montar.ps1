# Gera o programa e o instalador:  .\montagem\montar.ps1
# Saída em %USERPROFILE%\WinHubApp (caminho curto): WinHub\WinHub.exe e WinHub-Instalar.exe.
# A pasta dados da cópia de teste é mantida e nunca entra no instalador. Feche o WinHub antes.
param([string]$Python = "python", [string]$Destino = "$env:USERPROFILE\WinHubApp")
$ErrorActionPreference = "Stop"
$r = Split-Path $PSScriptRoot  # a raiz do projeto
if (Get-Process WinHub -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$Destino\*" }) {
    throw "feche o WinHub de teste antes de montar"
}
$b = "$r\build"
New-Item -ItemType Directory -Force $b, $Destino | Out-Null
$dll = "$r\app\nativo\WinHubBarra.dll"
if (-not (Test-Path $dll)) { throw "falta a DLL da barra: rode .\montagem\compilar_dll.ps1" }
& $Python "$r\montagem\icone.py" "$b\winhub.ico"
if ($LASTEXITCODE -ne 0) { throw "o ícone falhou" }
& $Python "$r\montagem\propriedades.py" $b "WinHub.exe" "WinHub"
if ($LASTEXITCODE -ne 0) { throw "as propriedades falharam" }
& $Python "$r\montagem\propriedades.py" $b "WinHub-Instalar.exe" "Instalador do WinHub"
if ($LASTEXITCODE -ne 0) { throw "as propriedades do instalador falharam" }

$dados = "$Destino\WinHub\dados"
$guardados = "$Destino\dados-guardados"
if (Test-Path -LiteralPath $dados) {
    if (Test-Path -LiteralPath $guardados) { throw "já existe $guardados de uma montagem que falhou; confira antes" }
    Move-Item -LiteralPath $dados -Destination $guardados
}
try {
    & $Python -m PyInstaller --noconfirm --clean --noupx --windowed --name WinHub --icon "$b\winhub.ico" --version-file "$b\WinHub.versao.txt" `
      --add-data "$r\app\interface;interface" --add-data "$r\app\cena;cena" --add-data "$dll;nativo" --add-data "$r\app\fontes;fontes" --add-data "$r\app\nucleo\idiomas.txt;nucleo" --add-data "$r\app\versao.json;." `
      --collect-all winrt --paths "$r\app" `
      --distpath $Destino --workpath "$b\app" --specpath "$b\app" --log-level ERROR "$r\app\app.py"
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
  --add-data "$b\app.zip;." --add-data "$r\app\versao.json;." --add-data "$r\app\app.json;." --add-data "$b\winhub.ico;." --add-data "$r\montagem\termos.txt;." `
  --distpath $Destino --workpath "$b\inst" --specpath "$b\inst" --log-level ERROR "$r\montagem\instalador.py"
if ($LASTEXITCODE -ne 0) { throw "a montagem do instalador falhou" }
