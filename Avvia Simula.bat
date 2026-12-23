@echo off
setlocal
pushd "%~dp0" || exit /b 1

if not exist ".venv\Scripts\python.exe" (
    echo Ambiente virtuale mancante. Esegui questi comandi dalla cartella del progetto:
    echo   python -m venv .venv
    echo   .\.venv\Scripts\python.exe -m pip install -e .
    pause
    popd
    exit /b 1
)

".venv\Scripts\python.exe" launch_ui.py %*
set "SIMULA_EXIT_CODE=%ERRORLEVEL%"
if not "%SIMULA_EXIT_CODE%"=="0" pause
popd
exit /b %SIMULA_EXIT_CODE%
