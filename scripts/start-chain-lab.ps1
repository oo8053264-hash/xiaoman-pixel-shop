$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    if (-not (Test-Path '.chain-env/Scripts/python.exe')) { uv venv .chain-env }
    & uv pip install --python .chain-env/Scripts/python.exe -r chain/requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Python environment installation failed' }
    if (-not (Test-Path 'chain/node_modules/@polkadot/api')) {
        Push-Location chain
        try { npm ci --no-audit --no-fund } finally { Pop-Location }
        if ($LASTEXITCODE -ne 0) { throw 'Node environment installation failed' }
    }
    node chain/chain.mjs identities
    if ($LASTEXITCODE -ne 0) { throw 'Dedicated identity initialization failed' }
    $public = Get-Content 'evidence/chain/identities-public.json' -Raw | ConvertFrom-Json
    $healthy = $null
    try { $healthy = Invoke-RestMethod 'http://127.0.0.1:8877/health' -TimeoutSec 2 } catch { }
    if ($healthy) {
        if ($healthy.validatorHotkey -ne $public.roles.validator.ss58) { throw 'Port 8877 belongs to another identity; refusing reuse' }
        Write-Output 'Dedicated signed Validator already running at http://127.0.0.1:8877'
        exit 0
    }
    $store = Join-Path $env:LOCALAPPDATA 'OrcaReplenishmentTestnet'
    New-Item -ItemType Directory -Path $store -Force | Out-Null
    $db = Join-Path $store 'task-b57298-application.sqlite3'
    $arguments = @('chain/validator.py','--db',('"'+$db+'"'),'--port','8877')
    $process = Start-Process -FilePath (Join-Path $root '.chain-env/Scripts/python.exe') -ArgumentList $arguments -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput (Join-Path $root 'chain/runtime-validator.log') -RedirectStandardError (Join-Path $root 'chain/runtime-validator-error.log') -PassThru
    $process.Id | Set-Content (Join-Path $store 'task-b57298-validator.pid')
    Write-Output "Signed Validator started PID $($process.Id): http://127.0.0.1:8877"
} finally { Pop-Location }
