# Build MSI using WiX Toolset (candle.exe and light.exe must be in PATH)
$root = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location $root

$wxs = Join-Path $root 'InventoryApp.wxs'
$outDir = Join-Path $root '..\installer\Output'
$out = Join-Path $outDir 'InventoryApp.msi'

if (-not (Get-Command candle.exe -ErrorAction SilentlyContinue)) {
    Write-Host "WiX candle.exe not found in PATH. Install WiX Toolset and ensure candle.exe and light.exe are in PATH."
    exit 1
}

New-Item -Path $outDir -ItemType Directory -Force | Out-Null
candle.exe $wxs -out InventoryApp.wixobj
# Include Wix UI extension when linking so WixUI_Minimal resolves
light.exe -ext WixUIExtension InventoryApp.wixobj -out $out
Write-Host "Wrote $out"
