@echo off
setlocal
cd /d "%~dp0" || exit /b 1
echo Phase 3 validation: http://127.0.0.1:8003/phase1/#phase3
python -c "import phase3.api,uvicorn" >nul 2>&1
if not errorlevel 1 (
    python -m uvicorn app.main:app --host 127.0.0.1 --port 8003
    exit /b
)
py -3.14 -m uvicorn app.main:app --host 127.0.0.1 --port 8003
if errorlevel 1 pause

