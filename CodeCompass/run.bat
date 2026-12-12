
    
  
@echo off
cd /d "%~dp0"
title CodeCompass Launcher
set "PY=python"
python --version >nul 2>&1
if errorlevel 1 set "PY=py"
%PY% --version >nul 2>&1
if errorlevel 1 (
 echo Please install Python from python.org first.
 pause
 exit /b 1
)
if not exist app.py (
 echo Place run.bat inside the CodeCompass folder beside app.py.
 pause
 exit /b 1
)
if not exist .venv\Scripts\python.exe (
 %PY% -m venv .venv
 if errorlevel 1 goto failed
)
if not exist .venv\installed.ok (
 .venv\Scripts\python.exe -m pip install -r requirements.txt
 if errorlevel 1 goto failed
 echo installed>.venv\installed.ok
)
.venv\Scripts\python.exe -m streamlit run app.py --server.headless=false
if errorlevel 1 goto failed
exit /b 0
:failed
echo Launch failed. See the error above.
pause
exit /b 1

