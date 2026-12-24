@echo off
setlocal
pushd "%~dp0" || exit /b 1
echo Installing the demo into a local .venv using your configured Python package source.
if exist ".venv\Scripts\python.exe" goto install
where py >nul 2>nul
if errorlevel 1 goto via_python
py -3 -m venv .venv
if errorlevel 1 goto failed
goto install
:via_python
python -m venv .venv
if errorlevel 1 goto failed
:install
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo Setup complete. Double-click refresh.bat to generate the dashboard.
goto done
:failed
echo Setup failed. Check Python availability and package access. See README.md for manual setup.
pause
popd
exit /b 1
:done
pause
popd
endlocal
