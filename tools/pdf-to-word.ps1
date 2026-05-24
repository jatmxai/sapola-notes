param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$InputPdf,

    [Parameter(Mandatory = $false, Position = 1)]
    [string]$OutputDocx,

    [switch]$Overwrite,

    [switch]$OpenAfter
)

$ErrorActionPreference = "Stop"

function Resolve-ExistingFile {
    param([string]$Path)

    $resolved = Resolve-Path -LiteralPath $Path -ErrorAction Stop
    $item = Get-Item -LiteralPath $resolved.Path
    if ($item.PSIsContainer) {
        throw "Input path is a directory, not a PDF: $Path"
    }
    return $item.FullName
}

function Get-DefaultOutputPath {
    param([string]$PdfPath)

    $directory = Split-Path -Parent $PdfPath
    $name = [System.IO.Path]::GetFileNameWithoutExtension($PdfPath)
    return Join-Path $directory "$name.docx"
}

$inputPath = Resolve-ExistingFile -Path $InputPdf

if ([System.IO.Path]::GetExtension($inputPath).ToLowerInvariant() -ne ".pdf") {
    throw "Input file must be a .pdf file: $inputPath"
}

if ([string]::IsNullOrWhiteSpace($OutputDocx)) {
    $outputPath = Get-DefaultOutputPath -PdfPath $inputPath
}
else {
    $outputPath = $OutputDocx
    if (-not [System.IO.Path]::IsPathRooted($outputPath)) {
        $outputPath = Join-Path (Get-Location).Path $outputPath
    }
    $outputPath = [System.IO.Path]::GetFullPath($outputPath)
}

if ([System.IO.Path]::GetExtension($outputPath).ToLowerInvariant() -ne ".docx") {
    throw "Output file must end with .docx: $outputPath"
}

$outputDirectory = Split-Path -Parent $outputPath
if (-not (Test-Path -LiteralPath $outputDirectory)) {
    New-Item -ItemType Directory -Force -Path $outputDirectory | Out-Null
}

if ((Test-Path -LiteralPath $outputPath) -and -not $Overwrite) {
    throw "Output already exists. Use -Overwrite to replace it: $outputPath"
}

$word = $null
$doc = $null

try {
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0

    Write-Host "Opening PDF in Word..."
    $doc = $word.Documents.Open($inputPath, $false, $false)

    Write-Host "Saving editable Word document..."
    $wdFormatXMLDocument = 16
    $doc.SaveAs2($outputPath, $wdFormatXMLDocument)
    $doc.Close(0)
    $doc = $null

    Write-Host "Created: $outputPath"

    if ($OpenAfter) {
        Start-Process -FilePath $outputPath
    }
}
finally {
    if ($doc -ne $null) {
        try { $doc.Close(0) } catch { }
        [System.Runtime.InteropServices.Marshal]::ReleaseComObject($doc) | Out-Null
    }
    if ($word -ne $null) {
        try { $word.Quit() } catch { }
        [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
    }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
