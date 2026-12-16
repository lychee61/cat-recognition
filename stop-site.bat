@echo off
chcp 65001 > nul 2>&1
title 停止猫协网站服务
cd /d "%~dp0"

set "PY="
if exist "C:\Users\86158\.workbuddy\binaries\python\versions\3.13.12\python.exe" (
  set "PY=C:\Users\86158\.workbuddy\binaries\python\versions\3.13.12\python.exe"
) else (
  for /f "delims=" %%i in ('where python 2^>nul') do (
    if not defined PY set "PY=%%i"
  )
)

if "%PY%"=="" (
  echo.
  echo   [ERROR] 找不到 Python 环境
  echo.
  pause
  exit /b 1
)

echo.
echo   正在停止网站服务...
"%PY%" -u "%~dp0backend\start.py" --stop
echo.
echo   已停止。现在可以关闭浏览器了。
echo.
timeout /t 4 /nobreak > nul
exit /b 0
