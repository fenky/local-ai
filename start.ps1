# ONLINE_AI 一鍵啟動腳本
# 用法：在專案根目錄執行 .\start.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

# 讀取使用者設定的服務埠（data/settings.json 的 server_port），預設 8700
$Port = 8700
$SettingsPath = Join-Path $Root "data\settings.json"
if (Test-Path $SettingsPath) {
    try {
        $saved = Get-Content $SettingsPath -Raw | ConvertFrom-Json
        if ($saved.server_port) { $Port = [int]$saved.server_port }
    } catch { }
}
$BaseUrl = "http://127.0.0.1:$Port"

Write-Host "=== ONLINE_AI 啟動中 ===" -ForegroundColor Green

# 若服務已在執行且可正常回應，直接開瀏覽器不重複啟動
$PidFile = Join-Path $Root ".tmp\server.pid"
if ((Test-Path $PidFile) -and (Get-Process -Id (Get-Content $PidFile) -ErrorAction SilentlyContinue)) {
    try {
        Invoke-WebRequest -Uri $BaseUrl -UseBasicParsing -TimeoutSec 3 | Out-Null
        Write-Host "服務已在執行中，直接開啟瀏覽器。" -ForegroundColor Yellow
        Start-Process $BaseUrl
        exit 0
    } catch {
        Write-Host "偵測到舊的 pid 檔但服務無回應，先停止舊程序再重新啟動。" -ForegroundColor Yellow
        Stop-Process -Id (Get-Content $PidFile) -Force -ErrorAction SilentlyContinue
        Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 1
    }
}

# 檢查前端產物
if (-not (Test-Path "$Root\frontend\dist\index.html")) {
    Write-Host "前端尚未建置，開始建置..." -ForegroundColor Yellow
    Push-Location "$Root\frontend"
    npm run build
    Pop-Location
}

# 啟動後端（會同時服務前端產物）
Write-Host "啟動後端 $BaseUrl ..." -ForegroundColor Green
if (-not (Test-Path "$Root\.tmp")) { New-Item -ItemType Directory -Path "$Root\.tmp" | Out-Null }
$LogOut = "$Root\.tmp\server.log"
$LogErr = "$Root\.tmp\server.err.log"
# 使用 pythonw.exe（無視窗版 Python），後端不會跳出任何終端機視窗
$proc = Start-Process -FilePath "$Root\venv\Scripts\pythonw.exe" `
    -ArgumentList "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "$Port" `
    -WorkingDirectory "$Root\backend" `
    -RedirectStandardOutput $LogOut -RedirectStandardError $LogErr `
    -WindowStyle Hidden -PassThru

# 記錄 PID 供 stop.ps1 停止使用
Set-Content -Path "$Root\.tmp\server.pid" -Value $proc.Id -Encoding ascii

# 健康檢查：輪詢最多 15 秒，確認服務真正啟動成功
$ok = $false
for ($i = 0; $i -lt 15; $i++) {
    Start-Sleep -Seconds 1
    if ($proc.HasExited) { break }
    try {
        Invoke-WebRequest -Uri $BaseUrl -UseBasicParsing -TimeoutSec 2 | Out-Null
        $ok = $true
        break
    } catch { }
}

if ($ok) {
    # 開啟瀏覽器
    Start-Process $BaseUrl
    Write-Host "完成。瀏覽器已開啟 $BaseUrl" -ForegroundColor Green
} else {
    Write-Host "啟動失敗：服務未在 15 秒內回應。" -ForegroundColor Red
    if ($proc.HasExited) {
        Write-Host "後端程序已結束（ExitCode: $($proc.ExitCode)），請檢查 .tmp\server.err.log。" -ForegroundColor Red
    } else {
        Write-Host "後端程序仍在執行但無法連線，可能是埠 $Port 被其他程式占用。" -ForegroundColor Red
        Write-Host "可在「系統」頁變更埠號，或檢查：Get-NetTCPConnection -LocalPort $Port -State Listen" -ForegroundColor Yellow
    }
    exit 1
}
