@echo off
rem Crea HR_Rescue.exe (Windows, Python 3.12 con tkinter). Ejecutar en esta carpeta.
py -3.12 -m venv .venv || goto :err
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip pyinstaller || goto :err
pyinstaller --noconfirm --onefile --windowed --name HR_Rescue ^
  --add-data "hrrescue\payload;hrrescue\payload" ^
  --exclude-module numpy --exclude-module PIL ^
  run_hrrescue.py || goto :err
echo.
echo Listo: dist\HR_Rescue.exe
exit /b 0
:err
echo FALLO la compilacion
exit /b 1
