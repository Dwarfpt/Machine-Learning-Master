param([Parameter(Mandatory = $true)][string]$Docx, [Parameter(Mandatory = $true)][string]$Pdf)
# Обновляет оглавление и поля документа в MS Word, сохраняет .docx и экспортирует PDF.
$ErrorActionPreference = 'Stop'
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
try {
    $d = $w.Documents.Open($Docx, $false, $false)
    $d.TablesOfContents.Item(1).Update()
    [void]$d.Fields.Update()
    $d.Repaginate()
    $d.TablesOfContents.Item(1).Update()
    [void]$d.Fields.Update()
    $pages = $d.ComputeStatistics(2)
    $d.Save()
    # 17 = wdExportFormatPDF; 1 = закладки по заголовкам
    $d.ExportAsFixedFormat($Pdf, 17, $false, 0, 0, 1, 1, 0, $true, $true, 1, $true, $true, $false)
    $d.Close($false)
    Write-Output "PAGES=$pages"
}
finally {
    $w.Quit()
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($w)
}
