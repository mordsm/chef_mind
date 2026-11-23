$ErrorActionPreference = 'Stop'
$root = 'C:\workspace\chef_mind'
$archive = Join-Path $root 'backups\chef-coordinated-20261123.enc'
if (Test-Path -LiteralPath $archive) { throw 'Backup target already exists.' }
$gateway = Get-NetTCPConnection -State Listen -LocalPort 8800 -ErrorAction Stop
$backend = Get-NetTCPConnection -State Listen -LocalPort 8801 -ErrorAction Stop
$gatewayProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($gateway.OwningProcess)"
$backendProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($backend.OwningProcess)"
if ($gatewayProcess.CommandLine -notmatch 'chef_mind\\scripts\\on_demand.py' -or
    $backendProcess.CommandLine -notmatch 'uvicorn app.main:app.*8801') {
    throw 'Unexpected listener; no processes stopped.'
}
try {
    Stop-ScheduledTask -TaskName ChefMind-OnDemand
    foreach ($processId in @($backend.OwningProcess, $gateway.OwningProcess)) {
        if (Get-Process -Id $processId -ErrorAction SilentlyContinue) {
            Stop-Process -Id $processId -Force
        }
    }
    if (Get-NetTCPConnection -State Listen -LocalPort 8800,8801 -ErrorAction SilentlyContinue) {
        throw 'A Chef listener remains active; backup was not started.'
    }
    Set-Location $root
    $env:PYTHONPATH = 'backend;.'
    & .\.venv\Scripts\python.exe scripts/encrypted_backup.py create $archive
    if ($LASTEXITCODE -ne 0) { throw 'Encrypted backup failed.' }
} finally {
    Start-ScheduledTask -TaskName ChefMind-OnDemand
}
