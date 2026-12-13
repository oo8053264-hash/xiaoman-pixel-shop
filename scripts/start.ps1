$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
try {
    $running = Invoke-RestMethod 'http://127.0.0.1:8765/api/state' -TimeoutSec 2
    if ($running.meta.id -in @('fresh-01','fresh-02','fresh-03')) { Write-Output 'Already running: http://127.0.0.1:8765'; exit 0 }
} catch { }
$server = Start-Process -FilePath (Get-Command python).Source -ArgumentList @('server.py','--port','8765') -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput (Join-Path $root 'server.log') -RedirectStandardError (Join-Path $root 'server-error.log') -PassThru
$server.Id | Set-Content (Join-Path $root 'server.pid')
Write-Output "Started PID $($server.Id): http://127.0.0.1:8765"
