# Compila app\nativo\WinHubBarra.dll (precisa do compilador C++ do Visual Studio):  .\montagem\compilar_dll.ps1
$ErrorActionPreference = "Stop"
$r = Split-Path $PSScriptRoot
$vs = & "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -property installationPath
if (-not $vs) { throw "não achei o Visual Studio com C++" }
$b = "$r\build\dll"
New-Item -ItemType Directory -Force $b | Out-Null
$cmd = "`"$vs\VC\Auxiliary\Build\vcvars64.bat`" >nul && cl /nologo /LD /EHsc /std:c++20 /O2 /MT /W3 /utf-8 /DUNICODE /D_UNICODE " +
    "`"$r\app\nativo\WinHubBarra.cpp`" /Fo`"$b\\`" /Fe`"$r\app\nativo\WinHubBarra.dll`" " +
    "/link /DEF:`"$r\app\nativo\WinHubBarra.def`" /IMPLIB:`"$b\WinHubBarra.lib`" ole32.lib oleaut32.lib runtimeobject.lib user32.lib WindowsApp.lib"
cmd /c $cmd
if ($LASTEXITCODE) { throw "a compilação falhou" }