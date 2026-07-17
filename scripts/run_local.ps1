[CmdletBinding()]
param(
    [switch]$NoSeed,
    [int]$ApiPort = 8000,
    [int]$WebPort = 5173
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    throw "Missing .venv. Run scripts\setup.ps1 first."
}

$Arguments = @("scripts/run_local.py", "--api-port", $ApiPort, "--web-port", $WebPort)
if ($NoSeed) {
    $Arguments += "--no-seed"
}
& $Python @Arguments
