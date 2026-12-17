# ONLINE_AI 一鍵推送至 GitHub
# 用法：先建立 GitHub repo，再修改下方 $RepoUrl，執行 .\push_github.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

# === GitHub repo 網址 ===
$RepoUrl = "https://github.com/fenky/local-ai.git"

if (-not (Test-Path "$Root\.git")) {
    git init
    git add .
    git commit -m "feat: ONLINE_AI 免費 AI API 主控台 v1.0"
}

git remote remove origin 2>$null
git remote add origin $RepoUrl
git branch -M main
git push -u origin main

Write-Host "推送完成：$RepoUrl" -ForegroundColor Green
