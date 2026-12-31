@echo off
setlocal EnableExtensions
rem Crea Renexus_Menu.exe (Windows, Python 3.10+ con tkinter).
rem Ejecutar desde la RAIZ del repo renexus (donde estan renexus/, modules/, assets/).
rem Requiere NexusCore: carpeta hermana ..\nexuscore o instalado en el entorno Python.

cd /d "%~dp0"
echo === Renexus Menu builder ===
echo Carpeta: %CD%
echo.

set "PY=py -3.12"
%PY% -V >nul 2>&1 || set "PY=py -3"
%PY% -V >nul 2>&1 || set "PY=python"
%PY% -V >nul 2>&1
if errorlevel 1 (
  echo [ERROR] No se encontro Python 3 en PATH.
  echo Instala Python 3.10+ ^(recomendado 3.12^) desde https://www.python.org/downloads/
  echo IMPORTANTE: durante la instalacion marca "tcl/tk and IDLE" y "Add python.exe to PATH".
  goto :err
)

echo [info] Python detectado:
%PY% -V
%PY% -c "import sys; print(sys.executable)"
echo.

rem Verificar tkinter (no se puede instalar por pip en CPython estandar de Windows)
%PY% -c "import tkinter; print('tkinter OK')" >nul 2>&1
if errorlevel 1 (
  echo [AVISO] tkinter no esta disponible en este Python.
  echo Intentando instalar paquete 'tk' por pip ^(puede no funcionar en Windows^)...
  %PY% -m pip install --upgrade pip >nul 2>&1
  %PY% -m pip install --upgrade tk >nul 2>&1
  %PY% -c "import tkinter" >nul 2>&1
  if errorlevel 1 (
    echo.
    echo [ERROR] tkinter sigue sin estar disponible.
    echo.
    echo Como solucionarlo:
    echo   1. Abre "Agregar o quitar programas" ^> Python ^> Modificar ^> Modify
    echo      y marca "tcl/tk and IDLE", o
    echo   2. Reinstala Python desde python.org y marca "tcl/tk and IDLE".
    echo   3. En Linux: sudo apt install python3-tk
    echo.
    goto :err
  )
)
echo [info] tkinter OK
echo.

if not exist "run_renexus_menu.py" (
  echo [ERROR] No encuentro run_renexus_menu.py en la carpeta actual.
  echo Ejecuta este .bat desde la RAIZ del repo renexus.
  goto :err
)
if not exist "modules" (
  echo [ERROR] No encuentro la carpeta modules\ en la carpeta actual.
  echo Ejecuta este .bat desde la RAIZ del repo renexus.
  goto :err
)

echo [info] Creando entorno virtual...
%PY% -m venv .venv
if errorlevel 1 goto :err
call .venv\Scripts\activate.bat
if errorlevel 1 goto :err

echo [info] Instalando dependencias de build...
python -m pip install --upgrade pip
if errorlevel 1 goto :err
python -m pip install --upgrade pyinstaller
if errorlevel 1 goto :err

rem NexusCore: preferir carpeta hermana ..\nexuscore
set "NC_ARGS="
if exist "..\nexuscore\nexuscore\__init__.py" (
  echo [info] Se incluira NexusCore desde ..\nexuscore
  set "NC_ARGS=--paths ..\nexuscore --add-data ..\nexuscore\nexuscore;nexuscore"
  if exist "..\nexuscore\nexuscore\payload" (
    set "NC_ARGS=%NC_ARGS% --add-data ..\nexuscore\nexuscore\payload;nexuscore\payload"
    echo [info] Se incluira payload de NexusCore ^(az01-data-mkfs, etc.^)
  ) else (
    echo [AVISO] No se encontro ..\nexuscore\nexuscore\payload
  )
) else (
  echo [info] No se encontro ..\nexuscore como carpeta hermana.
  python -c "import nexuscore, os, sys; print(os.path.dirname(nexuscore.__file__))" >nul 2>&1
  if errorlevel 1 (
    echo [ERROR] No se encontro NexusCore instalado en Python y tampoco ..\nexuscore.
    echo Coloca NexusCore como carpeta hermana ../nexuscore o instalalo en este Python.
    goto :err
  )
  echo [info] NexusCore detectado en Python; se empaquetara con --collect-submodules/--collect-data.
)

rem Asegurar inclusion de submodulos y data files (payloads no .py) de nexuscore
python -c "import nexuscore" >nul 2>&1
if not errorlevel 1 (
  echo [info] Se agregara --collect-submodules/--collect-data nexuscore.
  set "NC_ARGS=%NC_ARGS% --collect-submodules nexuscore --collect-data nexuscore"
)

rem Incluye sqlite3 ARM si existe en ubicaciones conocidas
set "SQLITE_ARGS="
if exist "assets\sqlite3" (
  set "SQLITE_ARGS=--add-data assets\sqlite3;assets"
  echo [info] Se incluira assets\sqlite3
) else if exist "tools\sqlite3" (
  set "SQLITE_ARGS=--add-data tools\sqlite3;tools"
  echo [info] Se incluira tools\sqlite3
) else (
  echo [AVISO] No se encontro sqlite3 ARM para empaquetar ^(assets\sqlite3 o tools\sqlite3^).
  echo         El exe podra usar uno seleccionado manualmente en la GUI.
)

echo.
echo [info] Compilando con PyInstaller...
python -m PyInstaller --noconfirm --onefile --windowed --name Renexus_Menu ^
  --add-data "renexus;renexus" ^
  --add-data "renexus_menu;renexus_menu" ^
  --add-data "assets;assets" ^
  --add-data "modules;modules" ^
  --add-data "nexuscore.lock;." ^
  %NC_ARGS% ^
  %SQLITE_ARGS% ^
  --hidden-import nexuscore ^
  --hidden-import nexuscore.build ^
  --hidden-import nexuscore.engine ^
  --hidden-import nexuscore.core_module ^
  --hidden-import nexuscore.az ^
  --hidden-import nexuscore.fdt ^
  --hidden-import nexuscore.sfx ^
  --hidden-import nexuscore.ext4x ^
  --hidden-import nexuscore.vendor ^
  --hidden-import nexuscore.vendor.ext4 ^
  --hidden-import nexuscore.vendor.fitpatch ^
  --hidden-import nexuscore.vendor.sevenzip ^
  --hidden-import nexuscore.vendor.xzblocks ^
  --hidden-import uuid --hidden-import lzma --hidden-import zlib --hidden-import hashlib --hidden-import struct --hidden-import json --hidden-import zipfile --hidden-import tempfile --hidden-import ctypes --hidden-import queue --hidden-import concurrent.futures --hidden-import urllib.request --hidden-import importlib.util --hidden-import argparse --hidden-import traceback ^
  --exclude-module numpy --exclude-module PIL --exclude-module matplotlib ^
  run_renexus_menu.py
if errorlevel 1 goto :err

if not exist "dist\Renexus_Menu.exe" (
  echo [ERROR] PyInstaller termino pero no se encontro dist\Renexus_Menu.exe
  goto :err
)

echo.
echo [OK] Listo: dist\Renexus_Menu.exe
echo.
pause
exit /b 0

:err
echo.
echo [FALLO] La compilacion no se completo.
echo Revisa los mensajes de arriba.
echo.
pause
exit /b 1
