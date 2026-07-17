[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    $SystemPython = Get-Command python -ErrorAction Stop
    & $SystemPython.Source -m venv (Join-Path $Root ".venv")
}

& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -e "${Root}\backend[dev]"

$Npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
if ($null -eq $Npm) {
    $Npm = Get-Command npm -ErrorAction Stop
}
& $Npm.Source --prefix (Join-Path $Root "frontend") ci

Write-Host "DataOS dependencies are ready. Run scripts\run_local.ps1 to start."
