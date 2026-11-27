function Stop-LedgerProcessTree {
    param([int]$RootProcessId)
    $children = @(Get-CimInstance Win32_Process -Filter "ParentProcessId = $RootProcessId")
    foreach ($child in $children) { Stop-LedgerProcessTree -RootProcessId $child.ProcessId }
    Stop-Process -Id $RootProcessId -ErrorAction SilentlyContinue
}

function Get-LedgerPreviewProcesses {
    param([string]$ProjectRoot)
    $pythonPath = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
    $nextPaths = @(
        (Join-Path $ProjectRoot 'frontend\node_modules\next\dist\bin\next'),
        (Join-Path $ProjectRoot 'frontend\node_modules\next\dist\server\lib\start-server.js')
    )
    Get-CimInstance Win32_Process | Where-Object {
        $details = $_
        $isPython = $details.ExecutablePath -eq $pythonPath -and $details.CommandLine -match '(?:^|\s)(?:app\.worker|app\.main:app)(?:\s|$)'
        $isFrontend = $false
        if ($details.ExecutablePath -and (Split-Path $details.ExecutablePath -Leaf) -eq 'node.exe') {
            foreach ($nextPath in $nextPaths) {
                if ($details.CommandLine -match ('(?:"|\s)' + [regex]::Escape($nextPath) + '(?:"|\s|$)')) { $isFrontend = $true }
            }
        }
        $isPython -or $isFrontend
    }
}

function Test-LedgerProcessAncestor {
    param([int]$ProcessId, [int[]]$RootIds)
    $seen = @{}
    while ($ProcessId -gt 0 -and -not $seen.ContainsKey($ProcessId)) {
        if ($RootIds -contains $ProcessId) { return $true }
        $seen[$ProcessId] = $true
        $details = Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId"
        if (-not $details) { break }
        $ProcessId = [int]$details.ParentProcessId
    }
    return $false
}

function Stop-LedgerPreviewProcesses {
    param([string]$ProjectRoot)
    foreach ($details in @(Get-LedgerPreviewProcesses -ProjectRoot $ProjectRoot)) {
        $current = Get-CimInstance Win32_Process -Filter "ProcessId = $($details.ProcessId)"
        if ($current -and $current.CreationDate -eq $details.CreationDate -and $current.CommandLine -eq $details.CommandLine) {
            Stop-LedgerProcessTree -RootProcessId $details.ProcessId
        }
    }
}
