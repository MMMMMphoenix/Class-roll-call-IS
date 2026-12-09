<#
.SYNOPSIS
  一键启动智慧课堂考勤系统（开发/本地体验模式）
.DESCRIPTION
  默认自动检查本地数据库配置；如未启动 MySQL，可通过 -UseSqlite 参数零配置直接以本地演示库启动体验。
#>
param(
    [switch]$UseSqlite
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root

if ($UseSqlite) {
    $env:DATABASE_URL = "sqlite:///$($Root.Path.Replace('\','/'))/.local_dev.db"
    Write-Host "[模式] 零配置本地 SQLite 演示模式: $env:DATABASE_URL" -ForegroundColor Cyan
} else {
    Write-Host "[模式] MySQL 8.0 生产对齐模式（请确保 docker compose up -d mysql 已运行）" -ForegroundColor Cyan
}

Write-Host "[1/3] 初始化数据库与脱敏演示种子数据..." -ForegroundColor Green
Push-Location (Join-Path $Root "backend")
& ".\.venv\Scripts\python.exe" -m app.db.init_db
Pop-Location

Write-Host "[2/3] 启动 Python FastAPI 后端 (http://127.0.0.1:8000)..." -ForegroundColor Green
$backendProc = Start-Process -FilePath (Join-Path $Root "backend\.venv\Scripts\uvicorn.exe") `
    -ArgumentList "app.main:app --host 127.0.0.1 --port 8000" `
    -WorkingDirectory (Join-Path $Root "backend") `
    -PassThru

Write-Host "[3/3] 启动 React 18 前端 WebUI (http://127.0.0.1:5173)..." -ForegroundColor Green
Write-Host ""
Write-Host "  访问地址:  http://localhost:5173" -ForegroundColor Yellow
Write-Host "  接口文档:  http://localhost:8000/docs" -ForegroundColor Yellow
Write-Host "  体验账号:  admin / Admin@2026 | T2021001 / Teacher@2026 | 2024010101 / Student@2026" -ForegroundColor Yellow
Write-Host "  按 Ctrl+C 停止服务" -ForegroundColor Gray
Write-Host ""

try {
    Push-Location (Join-Path $Root "frontend")
    npm run dev
} finally {
    if ($backendProc -and -not $backendProc.HasExited) {
        Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue
    }
    Pop-Location
}
