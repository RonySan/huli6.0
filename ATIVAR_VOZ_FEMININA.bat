@echo off
setlocal
title HULI - Voz feminina Helena
set "PASTA=C:\huli-estudo-v1\huli-estudo-v1"
if exist "%~dp0servidor.py" set "PASTA=%~dp0."
if not exist "%~dp0instalar_helena.py" (
    echo Extraia todo o ZIP em Downloads antes de executar.
    goto erro
)
if not exist "%PASTA%\.venv\Scripts\python.exe" (
    echo Nao encontrei o ambiente virtual da HULI em "%PASTA%".
    echo Copie os dois arquivos do ZIP para a pasta que contem servidor.py e tente de novo.
    goto erro
)
pushd "%PASTA%" || goto erro
".venv\Scripts\python.exe" -I "%~dp0instalar_helena.py"
if errorlevel 1 (
    popd
    goto erro
)
popd
pause
exit /b 0
:erro
pause
exit /b 1
