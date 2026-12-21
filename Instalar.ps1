# Hubs Idle: instala e cria o atalho na Área de Trabalho.
# Uso: clique com o botão direito neste arquivo > "Executar com o PowerShell"  (ou: powershell -ExecutionPolicy Bypass -File Instalar.ps1)
# Opções: -PastaAtalho <pasta>  cria o atalho em outra pasta (teste);  -SemAtalho  só compila.
param([string]$Destino = '', [string]$PastaAtalho = [Environment]::GetFolderPath('Desktop'), [switch]$SemAtalho)
$ErrorActionPreference = 'Stop'
$origem = $PSScriptRoot

# 1) onde instalar
if (-not $Destino) {
    Add-Type -AssemblyName System.Windows.Forms
    $dlg = New-Object System.Windows.Forms.FolderBrowserDialog
    $dlg.Description = 'Escolha a pasta onde o Hubs Idle será instalado (uma pasta nova "Hubs Idle" será criada dentro dela).'
    $dlg.SelectedPath = [Environment]::GetFolderPath('MyDocuments')
    if ($dlg.ShowDialog() -ne 'OK') { Write-Host 'Instalação cancelada.'; exit 1 }
    $Destino = Join-Path $dlg.SelectedPath 'Hubs Idle'
}
Write-Host "Instalando em: $Destino" -ForegroundColor Yellow

# 2) copia os arquivos (sem o histórico do git, sem o próprio instalador)
New-Item -ItemType Directory -Force -Path $Destino | Out-Null
if ((Resolve-Path $origem).Path -ne (Resolve-Path $Destino).Path) {
    robocopy $origem $Destino /E /XD .git __pycache__ .mypy_cache /XF Instalar.bat Instalar.ps1 /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "Não consegui copiar os arquivos para $Destino (código $LASTEXITCODE)." }
}
$raiz = $Destino
$app = Join-Path $raiz 'app_novo'

Write-Host "== Hubs Idle: conferindo o que precisa ==" -ForegroundColor Yellow
$csc = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path $csc)) { throw "Não achei o compilador do .NET Framework 4 (vem com o Windows 10/11). Procurei em $csc" }
$python = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\pythonw.exe'
if (-not (Test-Path $python) -and -not (Get-Command pythonw.exe -ErrorAction SilentlyContinue)) {
    Write-Warning "Python 3.13 não encontrado. Baixe em https://www.python.org/downloads/ e instale (marque 'Add python.exe to PATH'). O Hub abre, mas o bot não liga sem ele."
}
$webview = @('HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'HKCU:\Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}')
if (-not ($webview | Where-Object { Test-Path $_ })) {
    Write-Warning "WebView2 Runtime não encontrado (vem no Windows 11). Baixe em https://developer.microsoft.com/microsoft-edge/webview2/ (Evergreen Standalone)."
}
foreach ($dll in 'Microsoft.Web.WebView2.Core.dll', 'Microsoft.Web.WebView2.WinForms.dll', 'WebView2Loader.dll') {
    if (-not (Test-Path (Join-Path $app $dll))) { throw "Falta $dll em app_novo. Baixe o pacote NuGet 'Microsoft.Web.WebView2' e copie as DLLs (lib\net462 e runtimes\win-x64\native) para app_novo." }
}

Write-Host "== Compilando o Hub ==" -ForegroundColor Yellow
& (Join-Path $app 'compilar.ps1') -Saida 'HunteraHub.exe'
$exe = Join-Path $app 'HunteraHub.exe'
if (-not (Test-Path $exe)) { throw "A compilação não gerou o HunteraHub.exe." }

if (-not $SemAtalho) {
    $atalho = Join-Path $PastaAtalho 'Hubs Idle.lnk'
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($atalho)
    $s.TargetPath = $exe
    $s.WorkingDirectory = $app
    $s.IconLocation = (Join-Path $app 'hub.ico')
    $s.Description = 'Hubs Idle'
    $s.Save()
    Write-Host "Atalho criado: $atalho" -ForegroundColor Green
}
Write-Host "Pronto. Abra o 'Hubs Idle' e entre nas suas contas dentro dele (nenhuma senha é guardada pelo programa)." -ForegroundColor Green
