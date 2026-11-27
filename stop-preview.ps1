$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
. (Join-Path $PSScriptRoot "tools/process-tree.ps1")
$statePath = Join-Path $PSScriptRoot '.tmp/app-processes.json'
Stop-LedgerPreviewProcesses -ProjectRoot $PSScriptRoot
if (Test-Path -LiteralPath $statePath) { Remove-Item -LiteralPath $statePath }
Write-Host 'Ledger web, worker and frontend stopped. Run .\run.ps1 to start again.'
