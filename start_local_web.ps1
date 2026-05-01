$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $root ".runtime\python311-3.11.9\python.exe"
$runScript = Join-Path $root "scripts\run_web_backend.py"
$configPath = Join-Path $root "local_web_config.ps1"
$opsDir = Join-Path $root "ops"
$runtimeDir = Join-Path $opsDir "runtime"
$defaultSessionDb = Join-Path $runtimeDir "local_web_state.sqlite3"
$defaultAnswerLog = Join-Path $opsDir "answer_logs\local_web_answer_log.jsonl"
$pidPath = Join-Path $runtimeDir "local_web_backend.pid"
$statePath = Join-Path $runtimeDir "local_web_backend.state.json"
$bindHost = "127.0.0.1"
$port = 8020
$openBrowser = $true

if (Test-Path $configPath) {
    . $configPath
}

if ($script:LocalWebHost) {
    $bindHost = [string]$script:LocalWebHost
}
if ($script:LocalWebPort) {
    $port = [int]$script:LocalWebPort
}
if ($null -ne $script:LocalWebOpenBrowser) {
    $openBrowser = [bool]$script:LocalWebOpenBrowser
}
if ($script:LocalWebSessionDb) {
    $defaultSessionDb = [string]$script:LocalWebSessionDb
}
if ($script:LocalWebAnswerLog) {
    $defaultAnswerLog = [string]$script:LocalWebAnswerLog
}

if (-not (Test-Path $python)) {
    throw "Python runtime not found: $python"
}
if (-not (Test-Path $runScript)) {
    throw "Backend launcher not found: $runScript"
}

New-Item -ItemType Directory -Force -Path $opsDir | Out-Null
New-Item -ItemType Directory -Force -Path $runtimeDir | Out-Null
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $defaultAnswerLog) | Out-Null

if (-not $env:PILLTIME_LLM_PROVIDER) {
    if ($env:MODELSCOPE_ACCESS_TOKEN) {
        $env:PILLTIME_LLM_PROVIDER = "modelscope"
    }
    elseif ($env:GEMINI_API_KEY) {
        $env:PILLTIME_LLM_PROVIDER = "gemini"
    }
    elseif ($env:OPENAI_API_KEY) {
        $env:PILLTIME_LLM_PROVIDER = "openai"
    }
    else {
        $env:PILLTIME_LLM_PROVIDER = "evidence_only"
    }
}

$url = "http://$bindHost`:$port/"
$healthUrl = "http://$bindHost`:$port/api/health"
$requiredFeatureUrls = @(
    "http://$bindHost`:$port/criteria",
    "http://$bindHost`:$port/examples",
    "http://$bindHost`:$port/support-bank"
)

function Test-PillTimeHealth {
    param(
        [string]$Uri
    )
    try {
        $response = Invoke-RestMethod -Uri $Uri -Method Get -TimeoutSec 2
        return ($response.service -eq "pilltime-web-backend")
    }
    catch {
        return $false
    }
}

function Test-PillTimeRoute {
    param(
        [string]$Uri
    )
    try {
        $response = Invoke-WebRequest -UseBasicParsing -Uri $Uri -Method Get -TimeoutSec 2
        return ($response.StatusCode -eq 200)
    }
    catch {
        return $false
    }
}

function Test-PillTimeFeatureSurface {
    param(
        [string[]]$Uris
    )
    foreach ($uri in $Uris) {
        if (-not (Test-PillTimeRoute -Uri $uri)) {
            return $false
        }
    }
    return $true
}

function Get-ListeningProcessId {
    param(
        [string]$BindHost,
        [int]$Port
    )
    try {
        $connection = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction Stop |
            Where-Object { $_.LocalAddress -in @($BindHost, '0.0.0.0', '::', '::1') } |
            Select-Object -First 1
        if ($connection) {
            return [int]$connection.OwningProcess
        }
    }
    catch {
    }
    return $null
}

if (Test-Path $pidPath) {
    $existingRaw = (Get-Content $pidPath -ErrorAction SilentlyContinue | Select-Object -First 1).Trim()
    if ($existingRaw) {
        $existingPid = [int]$existingRaw
        $existingProcess = Get-Process -Id $existingPid -ErrorAction SilentlyContinue
        if ($existingProcess) {
            Write-Host "Stopping existing PillTime local web so the latest code can be loaded..."
            Stop-Process -Id $existingPid -Force -ErrorAction SilentlyContinue
            Start-Sleep -Milliseconds 400
        }
    }
}

$listenerPid = Get-ListeningProcessId -BindHost $bindHost -Port $port
if ($listenerPid) {
    $listenerProcess = Get-Process -Id $listenerPid -ErrorAction SilentlyContinue
    if ($listenerProcess -and (Test-PillTimeHealth -Uri $healthUrl)) {
        Write-Host "Stopping existing PillTime listener on port $port so the latest code can be loaded..."
        Stop-Process -Id $listenerPid -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 400
    }
}

Remove-Item $pidPath,$statePath -Force -ErrorAction SilentlyContinue

$arguments = '"' + $runScript + '" --host ' + $bindHost + ' --port ' + $port + ' --session-db "' + $defaultSessionDb + '" --log-path "' + $defaultAnswerLog + '"'
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $python
$psi.Arguments = $arguments
$psi.WorkingDirectory = $root
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $true
$proc = [System.Diagnostics.Process]::Start($psi)

$healthy = $false
for ($attempt = 0; $attempt -lt 60; $attempt++) {
    Start-Sleep -Milliseconds 500
    if ($proc.HasExited) {
        throw "The local web app exited early with code $($proc.ExitCode). Run scripts\\run_web_backend.py manually in a terminal to inspect the error."
    }
    if (Test-PillTimeHealth -Uri $healthUrl) {
        $healthy = $true
        break
    }
}

if (-not $healthy) {
    if (-not $proc.HasExited) {
        Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
    }
    throw "The local web app did not become healthy at $healthUrl. Run scripts\\run_web_backend.py manually in a terminal to inspect the error."
}

Set-Content -Path $pidPath -Value $proc.Id -Encoding ASCII
$state = [pscustomobject]@{
    server_pid = $proc.Id
    port = $port
    url = $url
    provider = $env:PILLTIME_LLM_PROVIDER
    session_db = $defaultSessionDb
    answer_log = $defaultAnswerLog
    started_at = (Get-Date).ToString('o')
}
$state | ConvertTo-Json | Set-Content -Path $statePath -Encoding UTF8

Write-Host "PillTime local web started."
Write-Host "URL: $url"
Write-Host "PID: $($proc.Id)"
Write-Host "Provider: $($env:PILLTIME_LLM_PROVIDER)"
Write-Host "Session DB: $defaultSessionDb"
Write-Host "Answer log: $defaultAnswerLog"

if ($openBrowser) {
    try {
        Start-Process $url | Out-Null
    }
    catch {
        Write-Warning "The local web app started successfully, but the browser could not be opened automatically. Open $url manually."
    }
}
