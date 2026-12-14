@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "port=8011"
set "python_cmd="
if exist ".venv\Scripts\python.exe" (
    set "python_cmd=".venv\Scripts\python.exe""
    goto :serve
)
if defined VIRTUAL_ENV if exist "%VIRTUAL_ENV%\Scripts\python.exe" (
    set "python_cmd="%VIRTUAL_ENV%\Scripts\python.exe""
    goto :serve
)
if exist "%USERPROFILE%\AppData\Local\Python\pythoncore-3.14-64\python.exe" (
    set "python_cmd="%USERPROFILE%\AppData\Local\Python\pythoncore-3.14-64\python.exe""
    goto :serve
)
py -3.14 -V >nul 2>&1
if not errorlevel 1 (
    set "python_cmd=py -3.14"
    goto :serve
)
set "python_cmd=python"
:serve
echo Phase 1 product review: http://127.0.0.1:%port%/product-benchmark
echo Open this address after Uvicorn reports startup. Keep this window open during live scoring.
%python_cmd% -m uvicorn phase1.api:app --host 127.0.0.1 --port %port%
set "server_exit=%errorlevel%"
if not "%server_exit%"=="0" (
    echo For missing dependencies run: %python_cmd% -m pip install -r requirements-phase1.txt
    echo For a port conflict check whether the dashboard is already open at the address above.
    echo Offline review: "%~dp0reports\product_phase1\coordination-review.html"
    pause
)
exit /b %server_exit%
