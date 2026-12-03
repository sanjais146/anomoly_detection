@echo off
setlocal
cd /d "%~dp0" || exit /b 1
echo Phase 1 review: http://127.0.0.1:8000/phase1/
echo Keep this window open during the review. Press Ctrl+C to stop.
python -c "import uvicorn, app.main" >nul 2>&1
if not errorlevel 1 (
    python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
    goto :finished
)
py -3.14 -c "import uvicorn, app.main" >nul 2>&1
if not errorlevel 1 (
    py -3.14 -m uvicorn app.main:app --host 127.0.0.1 --port 8000
    goto :finished
)
echo Unable to import the review app. In this folder run:
echo py -3.14 -m pip install -r requirements-phase1.txt
echo Then test startup with: py -3.14 -m uvicorn app.main:app --port 8000
pause
exit /b 1
:finished
set "server_exit=%errorlevel%"
if not "%server_exit%"=="0" pause
exit /b %server_exit%
