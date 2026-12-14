$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    & .\.venv\Scripts\python.exe -m team.control health
    if ($LASTEXITCODE) { throw "Team health failed. See diagnostics above." }
} finally { Pop-Location }
