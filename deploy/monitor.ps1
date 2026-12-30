$ErrorActionPreference = "Stop"

Set-Location (Join-Path $PSScriptRoot "..")

$folder = Join-Path $PSScriptRoot "reports"
New-Item -ItemType Directory -Force $folder | Out-Null

$services = @("db", "rag", "quiz", "api", "frontend")

$containers = foreach ($service in $services) {
    $id = docker compose -f docker-compose.full.yml ps -q $service

    if ($id) {
        $state = docker inspect --format '{{json .State}}' $id | ConvertFrom-Json

        [PSCustomObject]@{
            service = $service
            status = $state.Status
            health = $state.Health.Status
            container_id = $id
        }
    } else {
        [PSCustomObject]@{
            service = $service
            status = "unavailable"
            health = "unavailable"
            container_id = $null
        }
    }
}

$ids = @($containers | Where-Object { $_.container_id } |
    ForEach-Object { $_.container_id })

$stats = @()
if ($ids.Count -gt 0) {
    $stats = @(docker stats --no-stream --format "{{json .}}" $ids |
        ForEach-Object { $_ | ConvertFrom-Json })
}

$checks = foreach ($url in @(
    "http://localhost:5180/",
    "http://localhost:5180/rag/courses",
    "http://127.0.0.1:11434/api/tags"
)) {
    $timer = [System.Diagnostics.Stopwatch]::StartNew()
    try {
        $response = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 30
        $status = [int]$response.StatusCode
    } catch {
        $status = "ERROR"
    }
    $timer.Stop()

    [PSCustomObject]@{
        url = $url
        status = $status
        latency_ms = $timer.ElapsedMilliseconds
    }
}

$report = [ordered]@{
    timestamp = (Get-Date -Format o)
    git_commit = (git rev-parse HEAD)
    containers = @($containers)
    resources = $stats
    endpoint_checks = @($checks)
}

$file = Join-Path $folder ("monitor_" + (Get-Date -Format "yyyyMMdd_HHmmss") + ".json")

$report | ConvertTo-Json -Depth 10 |
    Set-Content $file -Encoding utf8

$containers | Format-Table service,status,health
$checks | Format-Table
$stats | Format-Table Name,CPUPerc,MemUsage
Write-Host "Monitoring report saved: $file"
