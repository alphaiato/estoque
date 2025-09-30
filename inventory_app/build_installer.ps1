# Build script: generates icon, builds exe with PyInstaller and optionally runs Inno Setup
param(
    [string]$PfxPath = $null,
    [string]$PfxPassword = $null
)

$root = if ($PSScriptRoot) { $PSScriptRoot } elseif ($MyInvocation.MyCommand.Definition) { Split-Path -Parent $MyInvocation.MyCommand.Definition } else { Get-Location }
Set-Location $root

Write-Host "Installing requirements..."
py -3 -m pip install -r requirements.txt

Write-Host "Generating icon..."
py -3 tools\gen_icon.py

$icon = Join-Path $root "assets\inventory_icon.ico"

Write-Host "Building exe with PyInstaller..."
py -3 -m PyInstaller --noconfirm --onefile --windowed --name InventoryApp --icon $icon gui.py

$iss = Join-Path $root "installer\InventoryApp.iss"
$setupExe = Join-Path $root "dist\InventoryApp.exe"

function Sign-FileIfPossible {
    param($file)
    if (-not $PfxPath) { return }
        # Try to find signtool: prefer existing in PATH, otherwise locate latest Windows Kits bin folder
        $signtoolCmd = (Get-Command signtool.exe -ErrorAction SilentlyContinue).Source
        if (-not $signtoolCmd) {
            $kitsRoot = "C:\Program Files (x86)\Windows Kits\10\bin"
            if (Test-Path $kitsRoot) {
                $latest = Get-ChildItem -Path $kitsRoot | Where-Object { $_.PSIsContainer } | Sort-Object Name -Descending | Select-Object -First 1
                if ($latest) {
                    $candidate = Join-Path $kitsRoot ($latest.Name + "\x64\signtool.exe")
                    if (Test-Path $candidate) { $signtoolCmd = $candidate }
                }
            }
        }
        if (-not $signtoolCmd) {
            Write-Host "signtool.exe not found. Skipping signing for $file." -ForegroundColor Yellow
            return
        }

        # Ensure PFX exists
        if (-not (Test-Path $PfxPath)) {
            Write-Host "PFX not found at path: $PfxPath. Skipping signing." -ForegroundColor Red
            return
        }

        # If password not provided, try to read installer/pfx_password.txt
+    if (-not $PfxPassword) {
            $pwFile = Join-Path $root 'installer\pfx_password.txt'
            if (Test-Path $pwFile) { $PfxPassword = (Get-Content $pwFile -ErrorAction SilentlyContinue).Trim() }
        }

        Write-Host "Signing $file with $PfxPath using $signtoolCmd"
        & $signtoolCmd sign /f $PfxPath /p $PfxPassword /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 "$file"
        if ($LASTEXITCODE -ne 0) {
            Write-Host "signtool failed for $file (exit $LASTEXITCODE)" -ForegroundColor Red
        } else {
            Write-Host "Signed: $file" -ForegroundColor Green
        }
}

if (Test-Path "C:\Program Files (x86)\Inno Setup 6\ISCC.exe") {
    Write-Host "Found Inno Setup. Building installer..."
    $iconDef = "/DIcon=`"" + $icon + "`""
    & "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" /DMyAppExe=$setupExe $iconDef $iss
    $installerOut = Join-Path $root "installer\Output\InventoryApp-Setup.exe"
        if (Test-Path $installerOut) { Write-Host "Built Inno Setup: $installerOut" }
} else {
    Write-Host "Inno Setup not found. Skipping installer build. To build installer, install Inno Setup and rerun this script."
}

if (Test-Path $setupExe) { Sign-FileIfPossible $setupExe }

Write-Host "Done."
