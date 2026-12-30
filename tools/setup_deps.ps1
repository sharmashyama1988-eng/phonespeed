# PhoneSpeed Dependency Installer (Python 3 + Official Google Android Platform-Tools ADB)
$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Root = Split-Path -Parent $PSScriptRoot
$LocalPt = Join-Path $Root "platform-tools"
$LocalAdb = Join-Path $LocalPt "adb.exe"

Write-Host ""
Write-Host "=========================================================" -ForegroundColor Cyan
Write-Host "   PHONESPEED SETUP - Dependency Installer & Verifier    " -ForegroundColor Cyan
Write-Host "=========================================================" -ForegroundColor Cyan
Write-Host ""

# 1. Check / Install Python 3
Write-Host "[1/4] Checking Python 3..." -ForegroundColor Yellow
$pyCmd = $null
if (Get-Command python -ErrorAction SilentlyContinue) {
    $pyVer = & python --version 2>&1
    if ($pyVer -match "Python 3") { $pyCmd = "python"; Write-Host "  OK: $pyVer" -ForegroundColor Green }
}
if (-not $pyCmd -and (Get-Command py -ErrorAction SilentlyContinue)) {
    $pyVer = & py -3 --version 2>&1
    if ($pyVer -match "Python 3") { $pyCmd = "py -3"; Write-Host "  OK: $pyVer" -ForegroundColor Green }
}
if (-not $pyCmd) {
    Write-Host "  Python 3 not found." -ForegroundColor Red
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        $ans = Read-Host "  Install Python 3.12 via winget now? [Y/n]"
        if ($ans -eq "" -or $ans -match "^[yY]") {
            winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
            Write-Host "  Installed Python 3.12. You may need to reopen setup.bat to refresh PATH." -ForegroundColor Green
        }
    } else {
        Write-Host "  Install manually from https://www.python.org/downloads/ (check 'Add Python to PATH')." -ForegroundColor Yellow
    }
}

# 2. Check / Download Official Google Android Platform-Tools (ADB)
Write-Host ""
Write-Host "[2/4] Checking Android Platform-Tools (ADB)..." -ForegroundColor Yellow
$foundAdb = $null
$candidates = @(
    $LocalAdb,
    "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe",
    "$env:ANDROID_HOME\platform-tools\adb.exe",
    "$env:ANDROID_SDK_ROOT\platform-tools\adb.exe",
    "C:\platform-tools\adb.exe",
    "C:\adb\adb.exe"
)
if (Get-Command adb -ErrorAction SilentlyContinue) {
    $foundAdb = (Get-Command adb).Source
} else {
    foreach ($c in $candidates) {
        if ($c -and (Test-Path $c)) { $foundAdb = $c; break }
    }
}

if ($foundAdb) {
    $ver = (& $foundAdb version 2>&1 | Select-Object -First 1)
    Write-Host "  OK: Found ADB at $foundAdb" -ForegroundColor Green
    Write-Host "      $ver" -ForegroundColor Gray
} else {
    Write-Host "  ADB not found. Downloading official Google platform-tools..." -ForegroundColor Yellow
    $zipUrl = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"
    $zipPath = Join-Path $env:TEMP "platform-tools-latest-windows.zip"
    try {
        Invoke-WebRequest -Uri $zipUrl -OutFile $zipPath -UseBasicParsing
        Write-Host "  Extracting to $LocalPt ..." -ForegroundColor Yellow
        if (Test-Path $LocalPt) { Remove-Item -Recurse -Force $LocalPt }
        Expand-Archive -Path $zipPath -DestinationPath $Root -Force
        Remove-Item -Force $zipPath -ErrorAction SilentlyContinue
        if (Test-Path $LocalAdb) {
            $foundAdb = $LocalAdb
            $ver = (& $foundAdb version 2>&1 | Select-Object -First 1)
            Write-Host "  OK: Installed portable ADB -> $LocalAdb" -ForegroundColor Green
            Write-Host "      $ver" -ForegroundColor Gray
        } else {
            throw "adb.exe missing after extraction."
        }
    } catch {
        Write-Host "  ERROR downloading platform-tools: $_" -ForegroundColor Red
        Write-Host "  Manual download: $zipUrl" -ForegroundColor Yellow
    }
}

# 3. Optionally add ADB folder to User PATH
Write-Host ""
Write-Host "[3/4] Checking User PATH for ADB..." -ForegroundColor Yellow
if ($foundAdb) {
    $adbDir = Split-Path -Parent $foundAdb
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if (-not $userPath) { $userPath = "" }
    $entries = $userPath -split ";" | Where-Object { $_ -ne "" }
    if ($entries -contains $adbDir) {
        Write-Host "  OK: $adbDir is already in User PATH." -ForegroundColor Green
    } else {
        $ans = Read-Host "  Add '$adbDir' to User PATH (so 'adb' works everywhere)? [Y/n]"
        if ($ans -eq "" -or $ans -match "^[yY]") {
            $newPath = ($entries + $adbDir) -join ";"
            [Environment]::SetEnvironmentVariable("Path", $newPath, "User")
            Write-Host "  OK: Added to User PATH (restart terminals to use 'adb' directly)." -ForegroundColor Green
        } else {
            Write-Host "  Skipped PATH update (PhoneSpeed auto-finds ADB anyway)." -ForegroundColor Gray
        }
    }
} else {
    Write-Host "  Skipped (ADB not installed)." -ForegroundColor Red
}

# 4. Verify ADB + PhoneSpeed scripts compile
Write-Host ""
Write-Host "[4/4] Verifying PhoneSpeed scripts & ADB devices..." -ForegroundColor Yellow
if ($pyCmd) {
    $toolFiles = @(Join-Path $Root "phonespeed.py") + (Get-ChildItem (Join-Path $Root "tools\*.py") | Select-Object -ExpandProperty FullName)
    if ($pyCmd -eq "python") {
        & python -m py_compile $toolFiles
    } else {
        & py -3 -m py_compile $toolFiles
    }
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  OK: All Python scripts compiled cleanly." -ForegroundColor Green
    } else {
        Write-Host "  ERROR: Python syntax check failed!" -ForegroundColor Red
    }
}
if ($foundAdb) {
    Write-Host "  Connected ADB devices:" -ForegroundColor Gray
    & $foundAdb devices -l
}

Write-Host ""
Write-Host "=========================================================" -ForegroundColor Cyan
if ($pyCmd -and $foundAdb) {
    Write-Host "   SETUP COMPLETE! Double-click main.bat to start.       " -ForegroundColor Green
} else {
    Write-Host "   SETUP INCOMPLETE - see errors above.                  " -ForegroundColor Red
}
Write-Host "=========================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Note: If your phone still does not show in 'adb devices', install your OEM USB driver (OPPO/Realme/Vivo/Samsung) or Google USB Driver." -ForegroundColor Gray
