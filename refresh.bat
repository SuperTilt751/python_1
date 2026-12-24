@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
set "PYTHON_EXE=python"
if exist ".venv\Scripts\python.exe" set "PYTHON_EXE=.venv\Scripts\python.exe"
if "%~1"=="" (
    "%PYTHON_EXE%" refresh.py
) else if exist "%~f1\." (
    "%PYTHON_EXE%" refresh.py --source "%~f1"
) else (
    "%PYTHON_EXE%" refresh.py --config "%~f1"
)
if errorlevel 1 (
    echo Refresh failed. Check the message above and README.md.
    pause
    popd
    exit /b 1
)
pause
start "" "output\LendingTrends.html"
popd
endlocal
