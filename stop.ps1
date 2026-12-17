# ONLINE_AI 一鍵停止腳本
# 用法：在專案根目錄執行 .\stop.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$PidFile = Join-Path $Root ".tmp\server.pid"

# 讀取使用者設定的服務埠（data/settings.json 的 server_port），預設 8700
$Port = 8700
$SettingsPath = Join-Path $Root "data\settings.json"
if (Test-Path $SettingsPath) {
    try {
        $saved = Get-Content $SettingsPath -Raw | ConvertFrom-Json
        if ($saved.server_port) { $Port = [int]$saved.server_port }
    } catch { }
}

Write-Host "=== ONLINE_AI 停止中 ===" -ForegroundColor Green

$stopped = $false

# 遞迴停止程序及其所有子程序（venv 的 pythonw.exe 會產生子程序，需一併清除）
function Stop-ProcessTree {
    param([int]$TargetId)
    $children = Get-CimInstance Win32_Process -Filter "ParentProcessId = $TargetId" -ErrorAction SilentlyContinue
    foreach ($c in $children) { Stop-ProcessTree -TargetId $c.ProcessId }
    Stop-Process -Id $TargetId -Force -ErrorAction SilentlyContinue
}

# 方式一：用 start.ps1 記錄的 PID 檔停止
if (Test-Path $PidFile) {
    $pidValue = Get-Content $PidFile -ErrorAction SilentlyContinue
    $proc = Get-Process -Id $pidValue -ErrorAction SilentlyContinue
    if ($proc) {
        Stop-ProcessTree -TargetId $pidValue
        Write-Host "已停止服務（PID: $pidValue，含子程序）。" -ForegroundColor Green
        $stopped = $true
    }
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
}

# 方式二：不管方式一是否成功，一律掃描殘留的 uvicorn 程序並停止
# （涵蓋手動啟動、以及換埠後舊埠仍殘留的舊實例）
$procs = Get-CimInstance Win32_Process -Filter "Name = 'python.exe' OR Name = 'pythonw.exe'" |
    Where-Object { $_.CommandLine -match "uvicorn" -and $_.CommandLine -match "main:app" }
foreach ($p in $procs) {
    # 重新確認程序仍存在，避免查詢與停止之間的競態錯誤
    if (Get-Process -Id $p.ProcessId -ErrorAction SilentlyContinue) {
        Stop-ProcessTree -TargetId $p.ProcessId
        Write-Host "已停止服務（PID: $($p.ProcessId)，含子程序）。" -ForegroundColor Green
        $stopped = $true
    }
}

# 安全檢查：若設定埠仍被占用（例如啟動器留下子程序），一併清除
$listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
    Select-Object -First 1
if ($listener) {
    Stop-ProcessTree -TargetId $listener.OwningProcess
    Write-Host "已清除仍占用埠 $Port 的程序（PID: $($listener.OwningProcess)）。" -ForegroundColor Green
    $stopped = $true
    Start-Sleep -Seconds 1
}

if (-not $stopped) {
    Write-Host "找不到正在執行的 ONLINE_AI 服務，無需停止。" -ForegroundColor Yellow
}