param([switch]$Restart)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
. (Join-Path $PSScriptRoot "tools/process-tree.ps1")
$python = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
$node = (Get-Command node -ErrorAction Stop).Source
$next = Join-Path $PSScriptRoot 'frontend/node_modules/next/dist/bin/next'
if (-not (Test-Path -LiteralPath $next)) { throw 'Install frontend packages first: cd frontend; npm ci' }
$owned = @(Get-LedgerPreviewProcesses -ProjectRoot $PSScriptRoot)
$listeners = @(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object { $_.LocalPort -in 8000,3000 })
foreach ($listener in $listeners) {
    if (-not (Test-LedgerProcessAncestor -ProcessId $listener.OwningProcess -RootIds @($owned | ForEach-Object { [int]$_.ProcessId }))) {
        throw "Port $($listener.LocalPort) is used by another application (PID $($listener.OwningProcess)). Ledger has left it running. Close that application before starting Ledger."
    }
}
if (-not $Restart -and ($listeners.LocalPort -contains 8000) -and ($listeners.LocalPort -contains 3000)) {
    try {
        $health = Invoke-RestMethod 'http://127.0.0.1:8000/health/ready' -TimeoutSec 5
        $session = Invoke-RestMethod 'http://127.0.0.1:3000/api/session' -TimeoutSec 5
        if ($health.status -eq 'ready' -and $session.csrf) {
            Write-Host 'Ledger is already running: http://127.0.0.1:3000'
            Write-Host 'To reload code or settings, use .\run.ps1 -Restart. To stop, use .\stop-preview.ps1.'
            return
        }
    } catch { Write-Host 'Recovering an incomplete Ledger preview...' }
}
if ($owned.Count) {
    Write-Host 'Stopping the previous Ledger preview...'
    Stop-LedgerPreviewProcesses -ProjectRoot $PSScriptRoot
}
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    $remaining = @(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object { $_.LocalPort -in 8000,3000 })
    if (-not $remaining.Count) { break }
    Start-Sleep -Milliseconds 200
}
if ($remaining.Count) { throw 'The preview ports have not been released yet. Retry in a few seconds.' }
New-Item -ItemType Directory -Force '.tmp' | Out-Null
$worker = $null
$web = $null
$frontend = $null
try {
    $worker = Start-Process -FilePath $python -ArgumentList '-m','app.worker' -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput '.tmp/worker.log' -RedirectStandardError '.tmp/worker-errors.log'
    $web = Start-Process -FilePath $python -ArgumentList '-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000','--no-access-log' -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput '.tmp/web.log' -RedirectStandardError '.tmp/web-errors.log'
    $frontend = Start-Process -FilePath $node -ArgumentList @(('"' + $next + '"'),'dev','--hostname','127.0.0.1','--port','3000') -WorkingDirectory (Join-Path $PSScriptRoot 'frontend') -WindowStyle Hidden -PassThru -RedirectStandardOutput '.tmp/frontend.log' -RedirectStandardError '.tmp/frontend-errors.log'
    @($worker,$web,$frontend) | ForEach-Object { @{ id=$_.Id; started=$_.StartTime.ToUniversalTime().ToString('o') } } | ConvertTo-Json | Set-Content '.tmp/app-processes.json'
    Write-Host 'Ledger: http://127.0.0.1:3000 - setup guide: docs/README.md'
    Write-Host 'Ctrl+C stops this preview. Logs are in .tmp. Use .\run.ps1 -Restart to restart it.'
    while (-not $frontend.WaitForExit(1000)) {
        if ($web.HasExited -or $worker.HasExited) { throw 'A Ledger service stopped. Check .tmp/web-errors.log and .tmp/worker-errors.log.' }
    }
    if ($frontend.ExitCode -ne 0) { throw 'The frontend stopped. Check .tmp/frontend-errors.log.' }
} finally {
    foreach ($process in @($frontend,$web,$worker)) {
        if ($process -and -not $process.HasExited) { Stop-LedgerProcessTree -RootProcessId $process.Id }
    }
}
