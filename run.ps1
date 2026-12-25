$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3.13 run.py @args
} elseif (Get-Command python3.13 -ErrorAction SilentlyContinue) {
    & python3.13 run.py @args
} else {
    Write-Error "Install CPython 3.13 (python.org) and enable the Python launcher."
}
exit $LASTEXITCODE
