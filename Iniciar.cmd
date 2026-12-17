@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || goto erro
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import lottery_intelligence, streamlit, plotly, alembic" 2>nul
if errorlevel 1 (
    "%PY%" -m pip install -e ".[dashboard]" || goto erro
)
"%PY%" iniciar.py
if not errorlevel 1 exit /b 0
:erro
echo Confira a mensagem acima e as instrucoes no README.
pause
exit /b 1
