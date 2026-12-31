# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files
from PyInstaller.utils.hooks import collect_submodules

datas = [('renexus', 'renexus'), ('renexus_menu', 'renexus_menu'), ('assets', 'assets'), ('modules', 'modules'), ('nexuscore.lock', '.'), ('assets/sqlite3', 'assets')]
hiddenimports = ['nexuscore', 'nexuscore.build', 'nexuscore.engine', 'nexuscore.core_module', 'nexuscore.az', 'nexuscore.fdt', 'nexuscore.sfx', 'nexuscore.ext4x', 'nexuscore.vendor', 'nexuscore.vendor.ext4', 'nexuscore.vendor.fitpatch', 'nexuscore.vendor.sevenzip', 'nexuscore.vendor.xzblocks', 'uuid', 'lzma', 'zlib', 'hashlib', 'struct', 'json', 'zipfile', 'tempfile', 'ctypes', 'queue', 'concurrent.futures', 'urllib.request', 'importlib.util', 'argparse', 'traceback']
datas += collect_data_files('nexuscore')
hiddenimports += collect_submodules('nexuscore')


a = Analysis(
    ['run_renexus_menu.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['numpy', 'PIL', 'matplotlib'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Renexus_Menu',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
