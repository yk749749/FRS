# 一键启动：固定使用项目自带的 .venv，避免误用系统 Python
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $root ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    Write-Host "未找到 .venv，请先按 README 创建虚拟环境并安装 requirements.txt" -ForegroundColor Red
    exit 1
}

Set-Location $root
& $python manage.py migrate
& $python manage.py runserver 127.0.0.1:8000
