@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Missing .venv. See README.md for installation.
  exit /b 1
)
if not defined AI4ROBOT_PORT set "AI4ROBOT_PORT=8501"
set "URL=http://127.0.0.1:%AI4ROBOT_PORT%"

rem 如果服务已经在跑，直接打开浏览器即可。
powershell -NoProfile -Command "try{(Invoke-WebRequest -UseBasicParsing '%URL%' -TimeoutSec 2).StatusCode}catch{exit 1}" >nul 2>&1
if not errorlevel 1 (
  start "" "%URL%"
  exit /b 0
)

".venv\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1 --server.port "%AI4ROBOT_PORT%" --server.headless false --server.showEmailPrompt false --browser.gatherUsageStats false
