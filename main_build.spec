# -*- mode: python ; coding: utf-8 -*-

import sys
sys.setrecursionlimit(5000)
import os
from PyInstaller.utils.hooks import collect_all

block_cipher = None

# --- CONFIGURATION ---
MAIN_SCRIPT = 'main.py'
APP_NAME = 'FaceSearchPro'
# ---------------------

# Initialize lists
datas = []
binaries = []
hiddenimports = [
    'sqlite3', 'winsound', 'uuid', 'json', 'numpy', 'PIL', 'cv2', 
    'face_recognition', 'torch', 'torchvision', 'ultralytics', 'deepface', 
    'tensorflow', 'tf_keras', 'sklearn', 'pandas', 'scipy', 'requests', 'chardet',
    'face_recognition_models'
]

# 1. Collect all from ULTRALYTICS
# tmp_ret = collect_all('ultralytics')
# datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]

# 2. Collect all from DEEPFACE
# tmp_ret_df = collect_all('deepface')
# datas += tmp_ret_df[0]; binaries += tmp_ret_df[1]; hiddenimports += tmp_ret_df[2]

# 3. Add Project Data Files
# Format: (Source Path, Destination Path)
if os.path.exists('Sounds'):
    datas.append(('Sounds', 'Sounds'))
if os.path.exists('face_search.db'):
    datas.append(('face_search.db', '.'))
if os.path.exists('yolov8n.pt'):
    datas.append(('yolov8n.pt', '.'))
if os.path.exists('yolov8n-face.pt'):
    datas.append(('yolov8n-face.pt', '.'))

# 4. Add SDK Bin Folder
# Check multiple locations for Bin folder relative to spec file
spec_dir = os.getcwd()
possible_sdk_paths = [
    os.path.join(spec_dir, "Bin"),
    os.path.join(spec_dir, "../Bin"),
    "j:/PySearchFacePro/Bin" # Absolute fallback
]

sdk_path = None
for p in possible_sdk_paths:
    if os.path.exists(p):
        sdk_path = os.path.abspath(p)
        break

if sdk_path:
    datas.append((sdk_path, 'Bin'))
    print(f"INFO: Bundling NetSDK from {sdk_path}")
else:
    print(f"WARNING: SDK 'Bin' folder not found! Application may not track hardware.")

# 5. Add face_recognition models manually to ensure they are present
try:
    import face_recognition_models
    fr_models_path = os.path.dirname(face_recognition_models.__file__)
    datas.append((fr_models_path, 'face_recognition_models'))
    print(f"INFO: Added face_recognition_models from {fr_models_path}")
except ImportError:
    print("WARNING: face_recognition_models not found. Application may fail at runtime.")

# --- ANALYSIS ---
a = Analysis(
    [MAIN_SCRIPT],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Handle excludes cautiously. If something is needed by a hidden import, excluding it here might break it.
    excludes=['tkinter.test'], 
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# --- EXE (OneDir Mode Strategy) ---
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False, # UPX can sometimes corrupt dlls
    console=True, # Keep console for now to see errors
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='face.ico' if os.path.exists('face.ico') else None
)

# --- COLLECT (Folder Assembly) ---
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=APP_NAME,
)
