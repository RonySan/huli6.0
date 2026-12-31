@echo off
setlocal
cd /d "%~dp0"
set "HULI_ENGINE=ollama"
set "HULI_OLLAMA_MODEL=qwen3:4b-instruct"
set "HULI_INICIO_LEVE=1"
echo HULI leve - Qwen3 4B. O primeiro uso pode baixar cerca de 2,5 GB.
call INICIAR_HULI.bat
