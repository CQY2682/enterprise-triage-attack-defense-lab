# Creates a Windows Desktop shortcut ("Enterprise Triage Lab.lnk") pointing to Launch Lab.bat.
$ErrorActionPreference = "Stop"

$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$TargetBat  = Join-Path $ProjectDir "Launch Lab.bat"

if (-not (Test-Path $TargetBat)) {
    Write-Error "Could not find 'Launch Lab.bat' in $ProjectDir"
    exit 1
}

$DesktopDir   = [Environment]::GetFolderPath("Desktop")
$ShortcutPath = Join-Path $DesktopDir "Enterprise Triage Lab.lnk"

$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath       = $TargetBat
$Shortcut.WorkingDirectory = $ProjectDir
$Shortcut.Description      = "Launch the Enterprise Triage Attack-to-Defense Lab"
$Shortcut.WindowStyle      = 1

# Use a clean built-in Windows shield/security icon when available
$Imageres = Join-Path $env:SystemRoot "System32\imageres.dll"
$Shell32  = Join-Path $env:SystemRoot "System32\shell32.dll"
if (Test-Path $Imageres) {
    $Shortcut.IconLocation = "$Imageres,101"
} elseif (Test-Path $Shell32) {
    $Shortcut.IconLocation = "$Shell32,48"
}

$Shortcut.Save()
Write-Host "Desktop shortcut created: $ShortcutPath" -ForegroundColor Green
