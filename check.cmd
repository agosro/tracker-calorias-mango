@echo off
rem Corre todos los controles. Se detiene en el primero que falla.
setlocal
set PYTHONUTF8=1
cd /d "%~dp0backend" || exit /b 1
.venv\Scripts\python.exe -m ruff check . || exit /b 1
.venv\Scripts\python.exe -m ruff format --check . || exit /b 1
.venv\Scripts\lint-imports.exe || exit /b 1
.venv\Scripts\python.exe -m pytest -q || exit /b 1
cd /d "%~dp0frontend" || exit /b 1
call npm.cmd run lint || exit /b 1
call npm.cmd run build || exit /b 1
echo Todos los controles pasaron.
