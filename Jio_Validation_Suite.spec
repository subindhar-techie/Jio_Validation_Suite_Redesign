# -*- mode: python ; coding: utf-8 -*-
import os
import sys
import pyzbar

block_cipher = None

pyzbar_dir = os.path.dirname(pyzbar.__file__)
datas = [
    ('assets', 'assets'),
    ('config.properties', '.'),
    (os.path.join(pyzbar_dir, 'libiconv.dll'), 'pyzbar'),
    (os.path.join(pyzbar_dir, 'libzbar-64.dll'), 'pyzbar'),
]

excludes = [
    'PyQt5.QtWebEngine',
    'PyQt5.QtWebEngineCore',
    'PyQt5.QtWebEngineWidgets',
    'PyQt5.Qt3D',
    'PyQt5.Qt3DAnimation',
    'PyQt5.Qt3DCore',
    'PyQt5.Qt3DExtras',
    'PyQt5.Qt3DInput',
    'PyQt5.Qt3DLogic',
    'PyQt5.Qt3DRender',
    'PyQt5.QtQuick',
    'PyQt5.QtQuickWidgets',
    'PyQt5.QtQml',
    'PyQt5.QtQmlModels',
    'PyQt5.QtQmlWorker',
    'PyQt5.QtSql',
    'PyQt5.QtXml',
    'PyQt5.QtBluetooth',
    'PyQt5.QtPositioning',
    'PyQt5.QtSensors',
    'PyQt5.QtWebKit',
    'PyQt5.QtWebKitWidgets',
    'PyQt5.QtMultimedia',
    'PyQt5.QtMultimediaWidgets',
    'PyQt5.QtNfc',
    'PyQt5.QtNetwork',
    'PyQt5.QtNetworkAuth',
    'PyQt5.QtLocation',
    'PyQt5.QtWebChannel',
    'PyQt5.QtWebSockets',
    'PyQt5.QtTest',
    # Exclude unused large third-party modules present in the global python environment
    'pandas',
    'numpy',
    'cv2',
    'matplotlib',
    'scipy',
    'torch',
    'torchvision',
    'transformers',
    'huggingface_hub',
    'grpc',
    'google',
    'lxml',
    'libxml2',
    'easyocr',
    'PySide6',
    'unittest',
    'test',
]

a = Analysis(
    ['src/main.py'],
    pathex=['src'],
    binaries=[],
    datas=datas,
    hiddenimports=[
        'openpyxl',
        'PIL.Image',
        'pyzbar',
        'pyzbar.pyzbar',
        'app.main_window',
        'app.theme',
        'core.first_card_validation.core.validation_engine',
        'core.first_card_validation.core.qr_processor',
        'core.first_card_validation.core.jio_validator',
        'core.first_card_validation.core.excel_generator',
        'core.first_card_validation.core.file_parsers',
        'core.first_card_validation.core.airtel_validation',
        'core.first_card_validation.utils.constants',
        'core.first_card_validation.utils.helpers',
        'core.machine_log_validation.core.script_validator',
        'core.mno_file_validator.core.file_comparator',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=['runtime_hook.py'],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# Filter binaries to exclude unused heavy Qt DLLs and MFC DLLs
excluded_binaries = {
    'opengl32sw.dll',
    'libglesv2.dll',
    'libegl.dll',
    'd3dcompiler_47.dll',
    'qt5quick.dll',
    'qt5qml.dll',
    'qt5qmlmodels.dll',
    'qt5websockets.dll',
    'qt5network.dll',
    'mfc140u.dll',
}

filtered_binaries = []
for name, path, type in a.binaries:
    base_name = os.path.basename(name).lower()
    if base_name in excluded_binaries:
        continue
    filtered_binaries.append((name, path, type))
a.binaries = filtered_binaries

# Filter a.datas to remove translation files (.qm files) and vendor metadata
filtered_datas = []
for name, path, type in a.datas:
    if name.endswith('.qm') or 'translations' in name:
        continue
    if 'setuptools' in name:
        continue
    filtered_datas.append((name, path, type))
a.datas = filtered_datas

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='Jio_Validation_Suite',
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
    icon='assets/icons/Reliance_Jio_Logo.svg.ico',
)
