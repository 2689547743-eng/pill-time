$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$configPath = Join-Path $root "local_web_config.ps1"
$runtimeDir = Join-Path $root "ops\runtime"
$pidPath = Join-Path $runtimeDir "local_web_backend.pid"
$statePath = Join-Path $runtimeDir "local_web_backend.state.json"
$bindHost = "127.0.0.1"
$port = 8020

if (Test-Path $configPath) {
    . $configPath
}

if ($script:LocalWebHost) {
    $bindHost = [string]$script:LocalWebHost
}
if ($script:LocalWebPort) {
    $port = [int]$script:LocalWebPort
}

$targetPid = $null
if (Test-Path $statePath) {
    try {
        $state = Get-Content $statePath -Raw | ConvertFrom-Json
        if ($state.server_pid) {
            $targetPid = [int]$state.server_pid
        }
    }
    catch {
    }
}
if (-not $targetPid -and (Test-Path $pidPath)) {
    $raw = (Get-Content $pidPath -ErrorAction SilentlyContinue | Select-Object -First 1).Trim()
    if ($raw) {
        $targetPid = [int]$raw
    }
}

if (-not $targetPid) {
    Write-Host "No recorded PillTime local web process found."
    Remove-Item $pidPath,$statePath -Force -ErrorAction SilentlyContinue
    exit 0
}

$process = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
if (-not $process) {
    Write-Host "No running process found for PID $targetPid."
    Remove-Item $pidPath,$statePath -Force -ErrorAction SilentlyContinue
    exit 0
}

Stop-Process -Id $targetPid -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 500
Remove-Item $pidPath,$statePath -Force -ErrorAction SilentlyContinue

Write-Host "Stopped PillTime local web."
Write-Host "PID: $targetPid"
Write-Host "URL was: http://$bindHost`:$port/"
