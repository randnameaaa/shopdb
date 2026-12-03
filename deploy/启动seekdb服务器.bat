@echo off
rem 双击启动 seekdb 服务器模式（绕过 PowerShell 执行策略限制）
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_seekdb_server.ps1" %*
echo.
pause
