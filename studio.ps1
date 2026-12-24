[CmdletBinding()]
param(
    [int]$Port = 43127,
    [string]$Library = (Join-Path (Split-Path -Parent $PSScriptRoot) 'PhiloForge-Library'),
    [string]$HomeDirectory = (Join-Path $PSScriptRoot '.scriptorium\studio'),
    [switch]$NoBrowser,
    [switch]$Rebuild
)
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
Push-Location $PSScriptRoot
try {
    $npm = if ($env:OS -eq 'Windows_NT') { 'npm.cmd' } else { 'npm' }
    $exe = if ($env:OS -eq 'Windows_NT') { 'target/debug/scriptorium-cli.exe' } else { 'target/debug/scriptorium-cli' }
    if ($Rebuild -or !(Test-Path -LiteralPath $exe)) {
        cargo build --locked -p scriptorium-cli
        if ($LASTEXITCODE) { throw 'Cargo build failed' }
    }
    if ($Rebuild -or !(Test-Path -LiteralPath 'apps/studio/dist/index.html')) {
        Push-Location apps/studio
        try {
            & $npm ci --no-audit --no-fund
            if ($LASTEXITCODE) { throw 'npm ci failed' }
            & $npm run build
            if ($LASTEXITCODE) { throw 'Studio build failed' }
        } finally { Pop-Location }
    }
    python -c 'import pydantic, docx, httpx, matplotlib, pymupdf, typst, networkx'
    if ($LASTEXITCODE) { throw 'Install Python 3.12+ dependencies using python -m pip install -r apps/host/requirements.txt' }
    $params = @('-m','apps.host.server','--port',"$Port",'--library',$Library,'--home',$HomeDirectory)
    if ($NoBrowser) { $params += '--no-browser' }
    python @params
    if ($LASTEXITCODE) { throw 'Studio host stopped with an error' }
} finally { Pop-Location }
