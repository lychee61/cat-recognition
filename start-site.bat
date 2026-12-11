@echo off
chcp 65001 > nul 2>&1
title 内大猫协 · 在线撸猫
cd /d "%~dp0"

rem ---------------------------------------------------------------
rem  自动寻找可用的 Python 解释器
rem ---------------------------------------------------------------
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
  echo   请确认这个路径存在：
  echo   C:\Users\86158\.workbuddy\binaries\python\versions\3.13.12\python.exe
  echo.
  pause
  exit /b 1
)

rem ---------------------------------------------------------------
rem  启动服务（后台，不阻塞本窗口）
rem ---------------------------------------------------------------
start "猫协网站服务" /min "%PY%" -u "%~dp0backend\start.py" --silent --log "%~dp0start.log"

rem ---------------------------------------------------------------
rem  等待网页服务就绪后打开浏览器
rem ---------------------------------------------------------------
set /a WAITED=0
:WAIT_LOOP
timeout /t 1 /nobreak > nul
set /a WAITED+=1
curl -s -o nul -w "" http://localhost:8765/index.html 2> nul
if not errorlevel 1 goto OPEN_BROWSER
if %WAITED% lss 90 goto WAIT_LOOP

echo.
echo   [WARN] 网站服务启动较慢或失败，请查看 start.log
echo.
pause
exit /b 1

:OPEN_BROWSER
echo.
echo   ============================================
echo     内大猫协 · 在线撸猫  已启动
echo   ============================================
echo     网站首页    http://localhost:8765
echo     猫咪图鉴    http://localhost:8765/cats.html
echo     摄像头诊断  http://localhost:8765/camera-test.html
echo     后端状态    http://localhost:5000
echo   ============================================
echo.
echo     提示：服务会在后台运行，可关闭此窗口。
echo     停止服务：双击 stop-site.bat
echo.

start "" "http://localhost:8765"
timeout /t 2 /nobreak > nul
exit /b 0
