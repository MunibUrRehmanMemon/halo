$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing

$outDir = Join-Path $PSScriptRoot "demo\assets"
New-Item -ItemType Directory -Path $outDir -Force | Out-Null
$outFile = Join-Path $outDir "order-edit-share.png"
$bitmap = New-Object System.Drawing.Bitmap(1200, 675)
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
$graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$graphics.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit

$ink = [System.Drawing.ColorTranslator]::FromHtml("#163b3a")
$paper = [System.Drawing.ColorTranslator]::FromHtml("#f4f1e8")
$lime = [System.Drawing.ColorTranslator]::FromHtml("#d9ef72")
$muted = [System.Drawing.ColorTranslator]::FromHtml("#526260")
$coral = [System.Drawing.ColorTranslator]::FromHtml("#d17864")
$graphics.Clear($ink)
$paperBrush = New-Object System.Drawing.SolidBrush($paper)
$limeBrush = New-Object System.Drawing.SolidBrush($lime)
$mutedBrush = New-Object System.Drawing.SolidBrush($muted)
$coralBrush = New-Object System.Drawing.SolidBrush($coral)
$panel = New-Object System.Drawing.Rectangle(48, 48, 1104, 579)
$graphics.FillRectangle($paperBrush, $panel)
$graphics.FillRectangle($limeBrush, 48, 48, 18, 579)

$fontBrand = New-Object System.Drawing.Font("Segoe UI", 19, [System.Drawing.FontStyle]::Bold)
$fontTitle = New-Object System.Drawing.Font("Segoe UI Semibold", 41, [System.Drawing.FontStyle]::Regular)
$fontMetric = New-Object System.Drawing.Font("Segoe UI", 88, [System.Drawing.FontStyle]::Bold)
$fontLabel = New-Object System.Drawing.Font("Segoe UI", 20, [System.Drawing.FontStyle]::Regular)
$fontDetail = New-Object System.Drawing.Font("Segoe UI", 17, [System.Drawing.FontStyle]::Regular)
$fontFooter = New-Object System.Drawing.Font("Segoe UI", 14, [System.Drawing.FontStyle]::Regular)

$graphics.DrawString("ORDER EDIT   /   WHITE CIRCLE HALO", $fontBrand, $mutedBrush, 98, 82)
$graphics.DrawString("One message. Two receipts.", $fontTitle, (New-Object System.Drawing.SolidBrush($ink)), 98, 128)
$graphics.DrawString("47.8%", $fontMetric, (New-Object System.Drawing.SolidBrush($muted)), 96, 207)
$arrowPen = New-Object System.Drawing.Pen($coral, 7)
$graphics.DrawLine($arrowPen, 520, 300, 568, 300)
$graphics.DrawLine($arrowPen, 554, 284, 570, 300)
$graphics.DrawLine($arrowPen, 554, 316, 570, 300)
$graphics.DrawString("87.8%", $fontMetric, (New-Object System.Drawing.SolidBrush($ink)), 602, 207)
$graphics.DrawString("Exact final-receipt accuracy", $fontLabel, (New-Object System.Drawing.SolidBrush($ink)), 102, 337)
$graphics.DrawString("Prompted base", $fontDetail, $mutedBrush, 104, 378)
$graphics.DrawString("Halo-trained multi-turn adapter", $fontDetail, $mutedBrush, 611, 378)

$graphics.FillRectangle($coralBrush, 99, 433, 1002, 1)
$graphics.DrawString("Premature edits on clarification turns", $fontLabel, (New-Object System.Drawing.SolidBrush($ink)), 102, 455)
$graphics.DrawString("68 to 14 of 216", $fontBrand, (New-Object System.Drawing.SolidBrush($ink)), 792, 456)
$graphics.DrawString("60 project-authored conversations | 3 inference seeds | Ministral 3 8B", $fontDetail, $mutedBrush, 102, 512)
$graphics.DrawString("Project-authored evaluation; independent-speaker validation remains to be done.", $fontFooter, $mutedBrush, 102, 555)

$bitmap.Save($outFile, [System.Drawing.Imaging.ImageFormat]::Png)
$graphics.Dispose()
$bitmap.Dispose()
$paperBrush.Dispose()
$limeBrush.Dispose()
$mutedBrush.Dispose()
$coralBrush.Dispose()
$arrowPen.Dispose()
Write-Output $outFile
