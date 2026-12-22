# Compila o Huntera Hub com o compilador que já vem no Windows. Uso: .\compilar.ps1 [-Saida nome.exe]
param([string]$Saida = 'HunteraHub.exe')
Set-Location $PSScriptRoot
& 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe' /nologo /codepage:65001 /target:winexe /platform:x64 /win32icon:hub.ico `
    /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.Web.Extensions.dll `
    /r:Microsoft.Web.WebView2.Core.dll /r:Microsoft.Web.WebView2.WinForms.dll "/out:$Saida" HunteraHub.cs Tema.cs Figuras.cs Imbuements.cs Ajustes.cs MelhorEquipamento.cs AccountCard.cs Contas.cs Cacada.cs Manual.cs Bestiario.cs Bosses.cs Blocos.cs Partys.cs Feedback.cs Raros.cs AvisosHub.cs Regras.cs ResumoDialog.cs
