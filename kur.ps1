<#
.SYNOPSIS
  Araçlar Windows kurulum betiği.
.DESCRIPTION
  Depo klasöründen veya doğrudan tek satırla çalıştırılabilir:
    irm https://raw.githubusercontent.com/Timujaponya/araclar/main/kur.ps1 | iex
#>
param(
    [string]$Klasor = "",
    [switch]$MasaustuKisayolu = $true,
    [switch]$Kaldir,
    [switch]$PathEkleme,
    [string]$Dal = "main"
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

function PythonBul {
    foreach ($aday in @("python", "py")) {
        $cmd = Get-Command $aday -ErrorAction SilentlyContinue
        if (-not $cmd) { continue }
        $arglar = if ($aday -eq "py") { @("-3", "-c", "import sys; print(sys.version_info >= (3, 10)); print(sys.executable)") }
                  else { @("-c", "import sys; print(sys.version_info >= (3, 10)); print(sys.executable)") }
        try {
            $cikti = & $cmd.Source @arglar 2>$null
            if ($LASTEXITCODE -eq 0 -and $cikti[0] -eq "True") {
                return $cikti[1].Trim()
            }
        } catch {}
    }
    return $null
}

$py = PythonBul
if (-not $py) {
    Write-Host "Python 3.10 veya üzeri bulunamadı." -ForegroundColor Red
    Write-Host "Kurmak için PowerShell'de şunu çalıştırıp yeni bir terminal aç:" -ForegroundColor Yellow
    Write-Host "  winget install --id Python.Python.3.12 -e" -ForegroundColor Cyan
    exit 1
}

$gecici = $null
$kok = if ($PSScriptRoot -and (Test-Path (Join-Path $PSScriptRoot "kur.py"))) { $PSScriptRoot } else { $null }

try {
    if (-not $kok) {
        $gecici = Join-Path ([IO.Path]::GetTempPath()) ("araclar-kur-" + [Guid]::NewGuid().ToString("N").Substring(0, 8))
        New-Item -ItemType Directory -Force $gecici | Out-Null
        $zip = Join-Path $gecici "araclar.zip"
        $url = "https://github.com/Timujaponya/araclar/archive/refs/heads/$Dal.zip"
        Write-Host "Araçlar indiriliyor ($Dal)..." -ForegroundColor Cyan
        Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
        Expand-Archive -Path $zip -DestinationPath $gecici -Force
        $kok = (Get-ChildItem -Directory $gecici | Where-Object { Test-Path (Join-Path $_.FullName "kur.py") } | Select-Object -First 1).FullName
        if (-not $kok) { throw "İndirilen arşivde kur.py bulunamadı." }
    }

    $arglar = @((Join-Path $kok "kur.py"), $(if ($Kaldir) { "kaldir" } else { "yukle" }), "--evet")
    if ($Klasor) { $arglar += @("--klasor", $Klasor) }
    if ($PathEkleme) { $arglar += "--path-ekleme" }
    if (-not $Kaldir -and $MasaustuKisayolu -and -not $Klasor) { $arglar += "--masaustu-kisayolu" }

    & $py @arglar
    exit $LASTEXITCODE
} finally {
    if ($gecici -and (Test-Path $gecici)) {
        Remove-Item -Recurse -Force $gecici -ErrorAction SilentlyContinue
    }
}
