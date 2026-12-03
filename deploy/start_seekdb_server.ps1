# 以服务器模式启动 seekdb（Windows）
#
#   .\start_seekdb_server.ps1              # 默认端口 2881，数据目录 .\data\server
#   .\start_seekdb_server.ps1 -Port 2882   # 换端口
#
# 首次启动需要 bootstrap，大约 30~60 秒；看到 "端口 2881 已就绪" 再运行 Python 脚本。
# 停止：Ctrl+C，或 .\stop_seekdb_server.ps1

param(
    [int]$Port = 2881,
    [string]$BaseDir = ""
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path   # 脚本所在目录
if ([string]::IsNullOrWhiteSpace($BaseDir)) {
    $BaseDir = Join-Path $root "data\server"
}
New-Item -ItemType Directory -Force -Path $BaseDir | Out-Null

# 找 seekdb.exe：优先 venv 里的 pylibseekdb 包
$candidates = @(
    (Join-Path $root "..\.venv\Lib\site-packages\pylibseekdb\bin\seekdb.exe"),
    (Join-Path $root ".venv\Lib\site-packages\pylibseekdb\bin\seekdb.exe")
)
$exe = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $exe) {
    $exe = (Get-Command seekdb.exe -ErrorAction SilentlyContinue).Source
}
if (-not $exe) {
    Write-Host "[错误] 找不到 seekdb.exe。请先 pip install pylibseekdb，或用 Docker："
    Write-Host "       docker run -d -p ${Port}:2881 --name seekdb oceanbase/seekdb"
    exit 1
}
$exe = (Resolve-Path $exe).Path

if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    Write-Host "[跳过] 端口 $Port 已在监听，seekdb 应该已经在运行。"
    exit 0
}

Write-Host "[启动] $exe"
Write-Host "[数据] $BaseDir"
Write-Host "[端口] $Port"

$proc = Start-Process -FilePath $exe `
    -ArgumentList @("--nodaemon", "--base-dir", $BaseDir, "--port", $Port) `
    -PassThru -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $BaseDir "stdout.log") `
    -RedirectStandardError  (Join-Path $BaseDir "stderr.log")

Write-Host "[等待] 进程 PID=$($proc.Id)，正在 bootstrap ..."
for ($i = 1; $i -le 60; $i++) {
    Start-Sleep -Seconds 2
    $ready = $false
    try {
        $client = New-Object System.Net.Sockets.TcpClient
        $iar = $client.BeginConnect("127.0.0.1", $Port, $null, $null)
        if ($iar.AsyncWaitHandle.WaitOne(1000) -and $client.Connected) { $ready = $true }
        $client.Close()
    } catch { $ready = $false }

    if ($ready) {
        Write-Host "[就绪] 端口 $Port 可连接（用时约 $($i * 2) 秒）"
        Write-Host "       连接串：127.0.0.1:$Port  用户：root@sys  密码：空"
        Write-Host "       Python 里设置：`$env:SEEKDB_BACKEND=`"server`""
        exit 0
    }
    if ($proc.HasExited) {
        Write-Host "[失败] 进程已退出，看日志：$(Join-Path $BaseDir 'stderr.log')"
        exit 1
    }
    Write-Host "       已等待 $($i * 2) 秒 ..."
}
Write-Host "[超时] 120 秒仍未监听，看日志：$(Join-Path $BaseDir 'seekdb.log')"
exit 1
