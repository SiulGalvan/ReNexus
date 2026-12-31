#!/bin/sh
# Crea dist/Renexus_Menu.app (macOS, Python 3.10+ con tkinter: el de python.org lo trae).
# Ejecutar desde la RAIZ del repo. Requiere NexusCore en ../nexuscore (carpeta hermana) o instalado.
set -e
cd "$(dirname "$0")"
PY=${PY:-python3}
$PY -c "import tkinter" || { echo "[ERROR] Este Python no tiene tkinter (usa el instalador de python.org)."; exit 1; }
$PY -m venv .venv && . .venv/bin/activate
python -m pip install -q --upgrade pip pyinstaller
NC=""
[ -d ../nexuscore/nexuscore ] && NC="--paths ../nexuscore"
# NexusCore y los modulos se cargan dinamicamente: PyInstaller no ve sus imports de la libreria estandar (p. ej. uuid),
# por eso se listan aqui explicitamente.
python -m PyInstaller --noconfirm --windowed --name Renexus_Menu $NC \
  --add-data "renexus:renexus" --add-data "renexus_menu:renexus_menu" --add-data "assets:assets" \
  --add-data "modules:modules" --add-data "nexuscore.lock:." \
  --collect-submodules nexuscore --collect-data nexuscore \
  --hidden-import renexus --hidden-import renexus.splash --hidden-import renexus.macapp \
  --hidden-import uuid --hidden-import lzma --hidden-import zlib --hidden-import hashlib --hidden-import struct --hidden-import json --hidden-import zipfile --hidden-import tempfile --hidden-import ctypes --hidden-import queue --hidden-import concurrent.futures --hidden-import urllib.request --hidden-import importlib.util --hidden-import argparse --hidden-import traceback \
  --exclude-module numpy --exclude-module PIL --exclude-module matplotlib \
  run_renexus_menu.py
# El sqlite3 ARM de assets/ no depende del sistema; las descargas de macOS no llevan cuarentena si se generan aqui.
echo "[OK] dist/Renexus_Menu.app"
