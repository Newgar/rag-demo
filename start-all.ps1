param(
    [string]$FastApiHost = "127.0.0.1",
    [int]$FastApiPort = 8000,
    [int]$AuthPort = 3001,
    [int]$FrontendPort = 5173,
    [string]$FaissPython = "D:\program\anaconda\envs\faiss_env\python.exe"
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$appDir = Join-Path $root "app"
$frontendDir = Join-Path $root "frontend"
$authDir = Join-Path $root "mock-auth"

if (-not (Test-Path $appDir)) {
    throw "未找到 app 目录: $appDir"
}
if (-not (Test-Path $frontendDir)) {
    throw "未找到 frontend 目录: $frontendDir"
}
if (-not (Test-Path $authDir)) {
    throw "未找到 mock-auth 目录: $authDir"
}
if (-not (Test-Path $FaissPython)) {
    throw "未找到 faiss_env Python: $FaissPython"
}

Write-Host "启动 FastAPI / mock-auth / frontend ..."

$fastApiCmd = "Set-Location '$root'; & '$FaissPython' -m uvicorn app.main:app --host $FastApiHost --port $FastApiPort --reload"
$authCmd = "Set-Location '$authDir'; npm run dev"
$frontendCmd = "Set-Location '$frontendDir'; npm run dev -- --host 127.0.0.1 --port $FrontendPort"

Start-Process powershell -ArgumentList "-NoExit", "-Command", $fastApiCmd | Out-Null
Start-Process powershell -ArgumentList "-NoExit", "-Command", $authCmd | Out-Null
Start-Process powershell -ArgumentList "-NoExit", "-Command", $frontendCmd | Out-Null

Start-Sleep -Seconds 1

Write-Host "已发起启动:"
Write-Host " - FastAPI:    http://$FastApiHost`:$FastApiPort/docs"
Write-Host " - mock-auth:  http://127.0.0.1:$AuthPort/health"
Write-Host " - frontend:   http://127.0.0.1:$FrontendPort"
