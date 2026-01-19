# -*- mode: python ; coding: utf-8 -*-

import sys
import os
from PyInstaller.utils.hooks import collect_all

block_cipher = None

# Collect dependencies for face_recognition and deepface if needed
# Collect dependencies for face_recognition and deepface if needed
datas = []
binaries = []
hiddenimports = ['sqlite3', 'winsound', 'uuid', 'json', 'numpy', 'PIL', 'cv2', 'face_recognition', 'torch', 'torchvision', 'ultralytics', 'deepface', 'tensorflow', 'tf_keras']

# Collect all from ultralytics
tmp_ret = collect_all('ultralytics')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]

# Collect all from deepface
tmp_ret_df = collect_all('deepface')
datas += tmp_ret_df[0]; binaries += tmp_ret_df[1]; hiddenimports += tmp_ret_df[2]

# Add sound file
datas.append(('Sounds/sweetener.wav', '.'))

# Add Database
datas.append(('face_search.db', '.'))

# Add YOLO model
datas.append(('yolov8n.pt', '.'))

# Add NetSDK Bin folder
# Check multiple locations for Bin folder
sdk_path = os.path.abspath(os.path.join(os.getcwd(), "Bin")) # Default to local
if not os.path.exists(sdk_path):
    # Try one level up
    sdk_path = os.path.abspath(os.path.join(os.getcwd(), "../Bin"))

if os.path.exists(sdk_path):
    datas.append((sdk_path, 'Bin'))
    print(f"INFO: Bundling NetSDK from {sdk_path}")
else:
    print(f"WARNING: SDK Path not found at {sdk_path}. Application may not work with remote devices.")

# Collect face_recognition models
# face_recognition_models package usually has the .dat files
import face_recognition_models
fr_models_path = os.path.dirname(face_recognition_models.__file__)
datas.append((fr_models_path, 'face_recognition_models'))

a = Analysis(
    ['face_search_tk.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='FaceSearchPro',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True, # Console enabled for debugging
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='FaceSearchPro',
)
