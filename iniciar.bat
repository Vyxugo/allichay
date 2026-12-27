@echo off
title Allichay - NO CIERRES ESTA VENTANA
cd /d "%~dp0"
echo.
echo   Allichay se abre en tu navegador: http://localhost:8501
echo   NO CIERRES ESTA VENTANA mientras uses la app. Puedes minimizarla.
echo.
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m streamlit run app.py
) else (
  python -m streamlit run app.py
)
echo.
echo   La app se apago. Para usarla otra vez, abre iniciar.bat
pause
