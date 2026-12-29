# AnkhReflect installer for NinjaTrader 8. Idempotent. Only writes inside Documents\NinjaTrader 8\bin\Custom\AddOns\AnkhReflect\.
# Usage (PowerShell, from this folder):  powershell -ExecutionPolicy Bypass -File .\install.ps1
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$docs = [Environment]::GetFolderPath('MyDocuments')
$nt   = Join-Path $docs 'NinjaTrader 8'
if (-not (Test-Path $nt)) { throw "NinjaTrader 8 user folder not found: $nt (start NinjaTrader 8 once first)." }
$addons = Join-Path $nt 'bin\Custom\AddOns'
$dest   = Join-Path $addons 'AnkhReflect'
$src    = @(Get-ChildItem -Path (Join-Path $here 'Core\*.cs'), (Join-Path $here 'NT8\*.cs') -File)
if ($src.Count -eq 0) { throw "No source files found next to this script (expected Core\*.cs and NT8\*.cs)." }

New-Item -ItemType Directory -Force -Path $addons | Out-Null
if (Test-Path $dest) {
    $same = $true
    foreach ($f in $src) {
        $t = Join-Path $dest $f.Name
        if (-not (Test-Path $t) -or (Get-FileHash $t).Hash -ne (Get-FileHash $f.FullName).Hash) { $same = $false; break }
    }
    $extra = @(Get-ChildItem -Path $dest -Filter *.cs -File | Where-Object { $src.Name -notcontains $_.Name })
    if ($same -and $extra.Count -eq 0) { Write-Host "AnkhReflect is already installed and identical: $dest"; $skip = $true }
    else {
        # Move the old copy OUT of the compiled folder: NinjaTrader compiles every .cs under Custom, a backup inside would clash.
        Move-Item -Path $dest -Destination (Join-Path $nt ("AnkhReflect.bak-" + (Get-Date -Format 'yyyyMMdd-HHmmss'))) -Force
        Write-Host "Older copy moved to $nt (outside Custom, so it is not compiled)."
    }
}
if (-not $skip) {
    New-Item -ItemType Directory -Force -Path $dest | Out-Null
    foreach ($f in $src) { Copy-Item -Path $f.FullName -Destination (Join-Path $dest $f.Name) -Force }
    Write-Host ("Copied {0} files to {1}" -f $src.Count, $dest)
}
Write-Host ""
Write-Host "Next steps:"
Write-Host " 1. In NinjaTrader 8: New -> NinjaScript Editor."
Write-Host " 2. (No reference needed any more: DPAPI is called through crypt32.dll.) Prefer setup\Setup-AnkhReflect.cmd for the full one-click flow."
Write-Host " 3. Press F5 (compile). Fix nothing silently: send me any error text."
Write-Host " 4. Connect 'Simulated Data Feed' (or Playback) in Connections so Sim101 and MNQ prices exist."
Write-Host " 5. New -> AnkhReflect -> click 'Self-test (Sim101 only)'. Report: Documents\NinjaTrader 8\AnkhReflect-selftest-<date>.txt"
Write-Host "The self-test never touches any account whose name does not start with Sim."
