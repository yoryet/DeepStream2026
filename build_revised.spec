# -*- mode: python ; coding: utf-8 -*-
import sys
import os
from PyInstaller.utils.hooks import collect_all

block_cipher = None

# --- CONFIGURATION ---
MAIN_SCRIPT = 'face_search_tk.py'
APP_NAME = 'FaceSearchPro'
# ---------------------

target_arch = None
codesign_identity = None
entitlements_file = None

# Initialize lists
datas = []
binaries = []
hiddenimports = [
    'sqlite3', 'winsound', 'uuid', 'json', 'numpy', 'PIL', 'cv2', 
    'face_recognition', 'torch', 'torchvision', 'ultralytics', 'deepface', 
    'tensorflow', 'tf_keras', 'sklearn', 'pandas', 'scipy'
]

# 1. Collect all from ULTRALYTICS
tmp_ret = collect_all('ultralytics')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]

# 2. Collect all from DEEPFACE
tmp_ret_df = collect_all('deepface')
datas += tmp_ret_df[0]; binaries += tmp_ret_df[1]; hiddenimports += tmp_ret_df[2]

# 3. Add Project Data Files
# Format: (Source Path, Destination Path)
datas.append(('Sounds', 'Sounds'))
datas.append(('face_search.db', '.'))
datas.append(('yolov8n.pt', '.'))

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

# 5. Add face_recognition models
try:
    import face_recognition_models
    fr_models_path = os.path.dirname(face_recognition_models.__file__)
    datas.append((fr_models_path, 'face_recognition_models'))
except ImportError:
    print("WARNING: face_recognition_models not found")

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
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# --- EXE (OneFile Mode Strategy) ---
# To make it truly portable "Single File", we use OneFile.
# Note: Startup might be slower due to unpacking ~200MB+.
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True, # Keep True for debugging errors, change to False for production
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=target_arch,
    codesign_identity=codesign_identity,
    entitlements_file=entitlements_file,
    icon='face.ico' if os.path.exists('face.ico') else None
)
