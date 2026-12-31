@echo off
setlocal
cd /d "%~dp0"
title Atualizar HULI 6.3.1
set "PYHULI=C:\huli-estudo-v1\huli-estudo-v1\.venv\Scripts\python.exe"
if exist "%PYHULI%" (
    "%PYHULI%" -I atualizar_windows.py
    goto fim
)
if not exist "atualizar_windows.py" (
    echo Extraia todos os arquivos do ZIP na mesma pasta antes de iniciar.
    pause
    exit /b 1
)
for %%V in (3.12 3.11 3.13 3.14) do (
    py -%%V -I -c "import venv, sys; sys.exit(0 if sys.maxsize > 2**32 else 1)" >nul 2>&1
    if not errorlevel 1 (
        py -%%V -I atualizar_windows.py
        goto fim
    )
)
if exist "C:\HULI4\.venv\Scripts\python.exe" (
    "C:\HULI4\.venv\Scripts\python.exe" -I -c "import venv, sys; sys.exit(0 if (3,11) <= sys.version_info[:2] <= (3,14) and sys.maxsize > 2**32 else 1)" >nul 2>&1
    if not errorlevel 1 (
        "C:\HULI4\.venv\Scripts\python.exe" -I atualizar_windows.py
        goto fim
    )
)
python -I -c "import venv, sys; sys.exit(0 if (3,11) <= sys.version_info[:2] <= (3,14) and sys.maxsize > 2**32 else 1)" >nul 2>&1
if not errorlevel 1 (
    python -I atualizar_windows.py
    goto fim
)
echo Instale o Python 3.12 de 64 bits. No PowerShell, use:
echo winget install --id Python.Python.3.12 -e
echo Depois, feche esta janela e abra o ATUALIZAR_HULI.bat novamente.
echo Versoes detectadas:
py --list
:fim
pause
