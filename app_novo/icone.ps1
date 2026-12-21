# Desenha o ícone do Huntera Hub (escudo dourado com um H) e grava hub.ico.
Set-Location $PSScriptRoot
Add-Type -AssemblyName System.Drawing
function New-Desenho([int]$n) {
    $bmp = New-Object Drawing.Bitmap $n, $n
    $g = [Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = 'AntiAlias'
    $s = $n / 64.0
    $escudo = @(@(32,2), @(59,11), @(59,34), @(48,51), @(32,62), @(16,51), @(5,34), @(5,11)) |
        ForEach-Object { New-Object Drawing.PointF ([single]($_[0]*$s)), ([single]($_[1]*$s)) }
    $ouro = New-Object Drawing.Drawing2D.LinearGradientBrush (New-Object Drawing.Point 0,0), (New-Object Drawing.Point 0,$n),
        ([Drawing.Color]::FromArgb(255,214,120)), ([Drawing.Color]::FromArgb(196,138,44))
    $g.FillPolygon($ouro, [Drawing.PointF[]]$escudo)
    $dentro = $escudo | ForEach-Object { New-Object Drawing.PointF ([single](32*$s + ($_.X - 32*$s)*0.82)), ([single](31*$s + ($_.Y - 31*$s)*0.82)) }
    $g.FillPolygon((New-Object Drawing.SolidBrush ([Drawing.Color]::FromArgb(20,27,44))), [Drawing.PointF[]]$dentro)
    foreach ($r in @(@(19,17,8,30), @(37,17,8,30), @(27,28,10,8))) {
        $g.FillRectangle($ouro, [single]($r[0]*$s), [single]($r[1]*$s), [single]($r[2]*$s), [single]($r[3]*$s))
    }
    $g.Dispose()
    $m = New-Object IO.MemoryStream
    $bmp.Save($m, [Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
    , $m.ToArray()
}
$tamanhos = 16, 24, 32, 48, 64, 256
$imagens = @(foreach ($t in $tamanhos) { , (New-Desenho $t) })
$saida = New-Object IO.MemoryStream
$w = New-Object IO.BinaryWriter $saida
$w.Write([uint16]0); $w.Write([uint16]1); $w.Write([uint16]$tamanhos.Count)
$inicio = 6 + 16 * $tamanhos.Count
for ($i = 0; $i -lt $tamanhos.Count; $i++) {
    $lado = [byte]($tamanhos[$i] % 256)
    $w.Write($lado); $w.Write($lado); $w.Write([byte]0); $w.Write([byte]0); $w.Write([uint16]1); $w.Write([uint16]32)
    $w.Write([uint32]$imagens[$i].Length); $w.Write([uint32]$inicio)
    $inicio += $imagens[$i].Length
}
foreach ($img in $imagens) { $w.Write([byte[]]$img) }
[IO.File]::WriteAllBytes("$PSScriptRoot\hub.ico", $saida.ToArray())
[IO.File]::WriteAllBytes("$PSScriptRoot\hub_icone.png", $imagens[-1])
