@echo off
setlocal
cd /d "%~dp0"

set "PYTHON_EXE="
where py >nul 2>nul
if not errorlevel 1 set "PYTHON_EXE=py -3"

if not defined PYTHON_EXE if exist ".venv\Scripts\python.exe" set "PYTHON_EXE=.venv\Scripts\python.exe"

if not defined PYTHON_EXE if exist "C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe" set "PYTHON_EXE=C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe"

if not defined PYTHON_EXE (
  echo 找不到 Python 3.11 以上版本。
  echo 請先安裝 Python，或在終端機執行 scripts\web_demo.py。
  pause
  exit /b 1
)

echo 正在啟動 AI 智慧交通互動網站...
%PYTHON_EXE% scripts\web_demo.py --open-browser
endlocal
