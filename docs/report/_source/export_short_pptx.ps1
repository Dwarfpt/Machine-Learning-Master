# Экспорт NRG_zashchita_7_slides.pptx в PDF (и при -PngDir — в PNG по слайдам) через PowerPoint COM.
# Запуск из корня проекта:  powershell -ExecutionPolicy Bypass -File docs\report\_source\export_short_pptx.ps1 [-PngDir <папка>]
param([string]$PngDir = "")
$ErrorActionPreference = "Stop"
$report = Split-Path -Parent $PSScriptRoot
$pptx = Join-Path $report "NRG_zashchita_7_slides.pptx"
$pdfDir = Join-Path $report "pdf"
New-Item -ItemType Directory -Force $pdfDir | Out-Null
$pdf = Join-Path $pdfDir "NRG_zashchita_7_slides.pdf"

$app = $null; $pres = $null
try {
    $app = New-Object -ComObject PowerPoint.Application
    # Open(FileName, ReadOnly, Untitled, WithWindow)
    $pres = $app.Presentations.Open($pptx, -1, 0, 0)
    $pres.SaveAs($pdf, 32)   # ppSaveAsPDF
    Write-Output "PDF: $pdf"
    if ($PngDir) {
        New-Item -ItemType Directory -Force $PngDir | Out-Null
        foreach ($s in $pres.Slides) {
            $f = Join-Path $PngDir ("slide_{0}.png" -f $s.SlideIndex)
            $s.Export($f, "PNG", 1920, 1080)
            Write-Output "PNG: $f"
        }
    }
}
finally {
    if ($pres) { $pres.Close() }
    if ($app) { $app.Quit() }
    if ($pres) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($pres) }
    if ($app) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($app) }
    [GC]::Collect(); [GC]::WaitForPendingFinalizers()
}
