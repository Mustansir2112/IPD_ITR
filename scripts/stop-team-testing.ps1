$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    & .\.venv\Scripts\python.exe -m team.control stop
    if ($LASTEXITCODE) { throw "Team stop failed. See diagnostics above." }
} finally { Pop-Location }
