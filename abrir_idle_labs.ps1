# Abre o Idle Labs com a porta de controle, acessível apenas neste PC (127.0.0.1).
if (Get-Process -Name 'Idle Labs' -ErrorAction SilentlyContinue) {
    Write-Host 'Feche o Idle Labs antes de rodar este script.'
    exit 1
}
Start-Process 'D:\Jogos\Idle Labs\Idle Labs.exe' -ArgumentList '--remote-debugging-port=9222'
