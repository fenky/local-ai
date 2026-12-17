# ONLINE_AI 一鍵推送至 GitHub
# 用法：
#   .\push_github.ps1                      自動產生註解（update: 日期時間）
#   .\push_github.ps1 -Message "修改說明"   自訂註解（commit message）
#   或雙擊「推送GitHub.vbs」（自動產生註解）

param([string]$Message = "")

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

# === GitHub repo 網址 ===
$RepoUrl = "https://github.com/fenky/local-ai.git"

if (-not (Test-Path "$Root\.git")) {
    git init
}

# 一律加入所有變更，有變更才 commit（註解＝commit message）
git add -A
git diff --cached --quiet
if ($LASTEXITCODE -ne 0) {
    if ([string]::IsNullOrWhiteSpace($Message)) {
        $Message = "update: " + (Get-Date -Format "yyyy-MM-dd HH:mm")
    }
    git commit -m $Message
    Write-Host "已建立 commit：$Message" -ForegroundColor Yellow
} else {
    Write-Host "沒有新的變更，跳過 commit。" -ForegroundColor Yellow
}

git remote remove origin 2>$null
git remote add origin $RepoUrl
git branch -M main
git push -u origin main

Write-Host "推送完成：$RepoUrl" -ForegroundColor Green
