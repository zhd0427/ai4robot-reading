@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Missing .venv. See README.md for installation.
  exit /b 1
)
if not defined AI4ROBOT_PORT set "AI4ROBOT_PORT=8501"
".venv\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1 --server.port "%AI4ROBOT_PORT%" --browser.gatherUsageStats false
