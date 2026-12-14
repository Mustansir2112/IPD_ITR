[CmdletBinding()]
param(
    [switch]$LocalOnly,
    [ValidateRange(1,5)][int]$Slots = 5,
    [ValidateRange(1,480)][int]$Minutes = 120,
    [ValidateRange(1024,65535)][int]$Port = 8765,
    [ValidateRange(1024,65535)][int]$ModelPort = 11439
)
$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if (-not (Test-Path ".venv\Scripts\python.exe")) { throw "Create .venv using docs/TEAM_TESTING_GUIDE.md." }
    if (-not (Test-Path "frontend\node_modules\.bin\vite.cmd")) { throw "Run npm.cmd --prefix frontend ci first." }
    & .\.venv\Scripts\python.exe -c "import langgraph, fastapi, pymupdf, pdfplumber, reportlab, httpx, uvicorn, langchain_ollama, langgraph.checkpoint.sqlite.aio"
    if ($LASTEXITCODE) { throw "Install the backend dependencies listed in docs/TEAM_TESTING_GUIDE.md." }
    & npm.cmd --prefix frontend run build
    if ($LASTEXITCODE) { throw "Frontend build failed." }
    $options = @("--port", $Port, "--model-port", $ModelPort, "--slots", $Slots, "--minutes", $Minutes)
    if ($LocalOnly) { $options += "--local" }
    & .\.venv\Scripts\python.exe -m team.control start @options
    if ($LASTEXITCODE) { throw "Team startup failed. See diagnostics above." }
} finally { Pop-Location }
