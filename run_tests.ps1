<#
.SYNOPSIS
  Run the API test suite.

.EXAMPLE
  .\run_tests.ps1                         # full suite against the bundled demo API
  .\run_tests.ps1 -Marker smoke           # only smoke tests
  .\run_tests.ps1 -Env staging -Workers 4 # staging, 4 parallel workers
#>
param(
    [string]$Env = "local",
    [string]$Marker = "",
    [int]$Workers = 0,
    [int]$Reruns = 0
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment..."
    python -m venv .venv
    .\.venv\Scripts\python -m pip install -q -r requirements.txt
}

$pytestArgs = @("-m", "pytest", "--env", $Env)
if ($Marker)       { $pytestArgs += @("-m", $Marker) }
if ($Workers -gt 0) { $pytestArgs += @("-n", "$Workers") }
if ($Reruns -gt 0)  { $pytestArgs += @("--reruns", "$Reruns") }

.\.venv\Scripts\python @pytestArgs
$code = $LASTEXITCODE
Write-Host "`nHTML report: $PSScriptRoot\reports\report.html"
exit $code
