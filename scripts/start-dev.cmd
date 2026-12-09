@echo off
rem QMark 开发启动脚本（Windows）：环境守卫、双服务编排、统一退出链。
setlocal EnableExtensions
for /f "tokens=2 delims=:" %%A in ('chcp') do set "OLD_CP=%%A"
set "OLD_CP=%OLD_CP: =%"
chcp 65001 >nul

set "ROOT=%~dp0.."
set "BACKEND=%ROOT%\backend"
set "FRONTEND=%ROOT%\frontend"
set "API_PORT=28417"
set "WEB_PORT=28418"
set "MODE=all"
if /i "%~1"=="--backend" set "MODE=backend"
if /i "%~1"=="--frontend" set "MODE=frontend"
if not "%~1"=="" if /i not "%~1"=="--backend" if /i not "%~1"=="--frontend" (
  echo 用法: %~nx0 [--backend^|--frontend^]
  chcp %OLD_CP% >nul
  exit /b 2
)

set "ABNORMAL=0"

where uv >nul 2>&1
if errorlevel 1 (
  echo [守卫] 未找到 uv，请先安装 uv
  set "ABNORMAL=1"
  goto :finish
)
where node >nul 2>&1
if errorlevel 1 (
  echo [守卫] 未找到 node，请先安装 Node.js
  set "ABNORMAL=1"
  goto :finish
)
where npm >nul 2>&1
if errorlevel 1 (
  echo [守卫] 未找到 npm，请先安装 Node.js
  set "ABNORMAL=1"
  goto :finish
)
if not exist "%BACKEND%\.venv\Scripts\python.exe" (
  echo [守卫] 后端依赖未安装：cd backend ^&^& uv sync
  set "ABNORMAL=1"
  goto :finish
)
if not exist "%FRONTEND%\node_modules" (
  echo [守卫] 前端依赖未安装：cd frontend ^&^& npm install
  set "ABNORMAL=1"
  goto :finish
)
if /i not "%MODE%"=="frontend" (
  netstat -ano | findstr /C:":%API_PORT% " | findstr /C:"LISTENING" >nul
  if not errorlevel 1 (
    echo [守卫] 端口 %API_PORT% 已被占用
    set "ABNORMAL=1"
    goto :finish
  )
)
if /i not "%MODE%"=="backend" (
  netstat -ano | findstr /C:":%WEB_PORT% " | findstr /C:"LISTENING" >nul
  if not errorlevel 1 (
    echo [守卫] 端口 %WEB_PORT% 已被占用
    set "ABNORMAL=1"
    goto :finish
  )
)

rem 本地开发默认连随仓库的 SQLite（相对 backend/，即 backend/data/qmark.db）；
rem 外部已设置则不覆盖，需要连服务端 MySQL 时先在当前控制台 set QMARK_DATABASE_URL。
if not defined QMARK_DATABASE_URL set "QMARK_DATABASE_URL=sqlite:///./data/qmark.db"
if not defined QMARK_COOKIE_SECURE set "QMARK_COOKIE_SECURE=false"
rem 开发期默认 DEBUG 且落盘（backend\data\logs\），按天轮转、保留 30 天；外部已设置则沿用。
if not defined QMARK_LOG_LEVEL set "QMARK_LOG_LEVEL=DEBUG"
if not defined QMARK_LOG_FILE set "QMARK_LOG_FILE=./data/logs/qmark.log"

rem /B 让子进程共享当前控制台，Ctrl+C 与关窗一并终止全部服务。
if /i not "%MODE%"=="frontend" (
  pushd "%BACKEND%" || goto :finish
  start "QMark API" /B cmd /c "uv run uvicorn qmark.main:app --host 127.0.0.1 --port %API_PORT%"
  popd
)
if /i not "%MODE%"=="backend" (
  pushd "%FRONTEND%" || goto :finish
  start "QMark Web" /B cmd /c "npm run dev -- --port %WEB_PORT%"
  popd
)

echo QMark 启动完成：API http://127.0.0.1:%API_PORT% ，Web http://localhost:%WEB_PORT%
echo 按 Ctrl+C 停止全部服务。
waitfor QMarkStop >nul

:finish
chcp %OLD_CP% >nul
endlocal & exit /b %ABNORMAL%
